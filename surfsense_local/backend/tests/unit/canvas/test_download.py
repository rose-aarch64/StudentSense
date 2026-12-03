import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response
from starlette.routing import Route

from modules.canvas.download import TooLargeError, download
from tests.mcp_test_server import serving


async def _file(request: Request) -> Response:
    return Response(b"x" * 100)


async def _moved(request: Request) -> Response:
    return RedirectResponse("/file")


@pytest.fixture
def base():
    """A stand-in school's file host, on loopback."""
    app = Starlette(routes=[Route("/file", _file), Route("/moved", _moved)])
    with serving(app) as url:
        yield url


def test_a_file_within_the_limit_is_returned(base: str) -> None:
    """A file exactly at the limit is kept whole."""
    assert download(f"{base}/file", limit=100) == b"x" * 100


def test_a_file_over_the_limit_stops_the_download(base: str) -> None:
    """Whatever size Canvas claimed, the bytes are what count."""
    with pytest.raises(TooLargeError):
        download(f"{base}/file", limit=99)


def test_a_redirect_is_followed_and_the_limit_still_applies(base: str) -> None:
    """Canvas's link hands off to a storage host; the cap holds past the hop."""
    assert download(f"{base}/moved", limit=100) == b"x" * 100
    with pytest.raises(TooLargeError):
        download(f"{base}/moved", limit=99)
