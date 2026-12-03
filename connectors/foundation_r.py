"""Read Foundation R data products and Gold rows through its read-only API."""

import argparse
import json
import os
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


DATASETS = ("factory_daily_production", "sales_fulfillment", "sensor_latest", "sensor_minute")
MAX_RESPONSE = 16 * 1024 * 1024


class NoRedirect(HTTPRedirectHandler):
    """Keep the Foundation R reader token on the configured origin."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class GoldClient:
    def __init__(self, base_url: str, token: str) -> None:
        endpoint = urlsplit(base_url)
        if (
            endpoint.scheme not in {"http", "https"}
            or not endpoint.hostname
            or endpoint.username is not None
            or endpoint.path not in {"", "/"}
            or endpoint.query or endpoint.fragment
        ):
            raise ValueError("FOUNDATION_R_URL must be an HTTP(S) origin")
        if not token or not token.isascii() or any(char.isspace() for char in token):
            raise ValueError("Set FOUNDATION_R_READER_TOKEN to the reader token")
        self.base_url = base_url.rstrip("/")
        self.token = token
        self.opener = build_opener(NoRedirect())

    def _get(self, path: str, **query) -> dict:
        url = self.base_url + path
        if query:
            url += "?" + urlencode(query)
        request = Request(url, headers={"Authorization": f"Bearer {self.token}", "Accept": "application/json"})
        for attempt in range(2):
            try:
                with self.opener.open(request, timeout=15) as response:
                    body = response.read(MAX_RESPONSE + 1)
                if len(body) > MAX_RESPONSE:
                    raise ValueError("Foundation R response exceeds 16 MiB")
                return json.loads(body)
            except HTTPError as error:
                with error:
                    if error.code != 503 or attempt:
                        raise ValueError(f"Foundation R returned HTTP {error.code}") from None
                    delay = error.headers.get("Retry-After", "")
                    try:
                        payload = json.loads(error.read(4096))
                    except ValueError:
                        payload = {}
                if not isinstance(payload, dict) or payload.get("error") != "GOLD_BUSY" or not delay.isdigit():
                    raise ValueError("Foundation R returned HTTP 503") from None
                sleep(min(int(delay), 15))
            except URLError:
                raise ValueError("Unable to reach Foundation R") from None
        raise RuntimeError("Foundation R retry unexpectedly ended")

    def products(self) -> dict:
        return self._get("/v1/data-products")

    def latest_release(self) -> dict:
        return self._get("/v1/releases/latest")

    def gold(self, dataset: str, *, release: str | None = None, limit: int = 5, **filters) -> dict:
        if dataset not in DATASETS or not 1 <= limit <= 200:
            raise ValueError("Select a supported Gold dataset and a limit from 1 to 200")
        allowed = {"factory_id", "equipment_id", "sales_order_id", "date_from", "date_to"}
        if not filters.keys() <= allowed:
            raise ValueError("Unsupported Gold filter")
        if release is None:
            release = self.latest_release().get("release_snapshot_id")
        if not isinstance(release, str) or not release.isascii() or not release.isdigit():
            raise ValueError("Foundation R has no valid Gold release ID")
        result = self._get(f"/v1/gold/{dataset}", release=release, limit=limit, **filters)
        if result.get("release_snapshot_id") != release or result.get("table") != f"gold.{dataset}":
            raise ValueError("Foundation R returned a different release or table")
        return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--products", action="store_true")
    group.add_argument("--latest", action="store_true")
    group.add_argument("--gold", choices=DATASETS)
    parser.add_argument("--release")
    parser.add_argument("--limit", type=int, default=5)
    for filter_name in ("factory-id", "equipment-id", "sales-order-id", "date-from", "date-to"):
        parser.add_argument(f"--{filter_name}")
    args = parser.parse_args()
    try:
        client = GoldClient(os.environ.get("FOUNDATION_R_URL", "http://127.0.0.1:18502"), os.environ.get("FOUNDATION_R_READER_TOKEN", ""))
        if args.products:
            value = client.products()
        elif args.latest:
            value = client.latest_release()
        else:
            filters = {
                name: getattr(args, name)
                for name in ("factory_id", "equipment_id", "sales_order_id", "date_from", "date_to")
                if getattr(args, name) is not None
            }
            value = client.gold(args.gold, release=args.release, limit=args.limit, **filters)
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    print(json.dumps(value, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
