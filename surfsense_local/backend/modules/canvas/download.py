import httpx

TIMEOUT_SECONDS = 300


class TooLargeError(httpx.HTTPError):
    """The file is larger than SurfSense keeps."""


def download(url: str, limit: int) -> bytes:
    """Canvas signs a file's link, and it may sit on another host. A client of
    its own keeps the Canvas token from ever travelling there.

    Redirects are followed: Canvas's download link hands off to its storage host.
    """
    with (
        httpx.Client(follow_redirects=True, timeout=TIMEOUT_SECONDS) as http,
        http.stream("GET", url) as response,
    ):
        response.raise_for_status()
        data = bytearray()
        for chunk in response.iter_bytes():
            data += chunk
            if len(data) > limit:
                raise TooLargeError(f"larger than {limit} bytes")
        return bytes(data)
