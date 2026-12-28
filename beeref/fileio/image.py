# This file is part of DevRef (forked from BeeRef).
#
# DevRef is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# DevRef is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with DevRef.  If not, see <https://www.gnu.org/licenses/>.

"""Image and web-dragged media loading (HTTP/HTTPS, CDN Referer headers,
HTML <img>/<video>/srcset extraction, Google/Bing image redirect unwrapping,
data: URIs, and in-memory browser drag fallbacks).
"""

import base64
import hashlib
import logging
import os
import os.path
import re
import shutil
import subprocess
import tempfile
from urllib import parse, request
from urllib.error import URLError

from PyQt6 import QtCore, QtGui
import exif
from lxml import etree
import plum

logger = logging.getLogger(__name__)

BROWSER_USER_AGENT = (
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
    'AppleWebKit/537.36 (KHTML, like Gecko) '
    'Chrome/131.0.0.0 Safari/537.36'
)

MEDIA_URL_EXTENSIONS = {
    '.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp', '.svg', '.tif', '.tiff',
    '.ico', '.avif', '.mp4', '.m4v', '.mov', '.webm', '.mkv', '.avi', '.wmv',
}

# Known CDN host -> required Referer origin so hotlink/bot filters return 200 OK
CDN_REFERER_MAP = {
    'artstation.com': 'https://www.artstation.com/',
    'pinimg.com': 'https://www.pinterest.com/',
    'pinterest.com': 'https://www.pinterest.com/',
    'pximg.net': 'https://www.pixiv.net/',
    'twimg.com': 'https://x.com/',
    'redd.it': 'https://www.reddit.com/',
    'discordapp.net': 'https://discord.com/',
    'discordapp.com': 'https://discord.com/',
    'behance.net': 'https://www.behance.net/',
    'imgur.com': 'https://imgur.com/',
    'instagram.com': 'https://www.instagram.com/',
    'cdninstagram.com': 'https://www.instagram.com/',
    'fbcdn.net': 'https://www.facebook.com/',
}

CONTENT_TYPE_EXT_MAP = {
    'image/jpeg': '.jpg',
    'image/jpg': '.jpg',
    'image/png': '.png',
    'image/gif': '.gif',
    'image/webp': '.webp',
    'image/bmp': '.bmp',
    'image/svg+xml': '.svg',
    'image/avif': '.avif',
    'video/mp4': '.mp4',
    'video/webm': '.webm',
    'video/quicktime': '.mov',
    'video/x-matroska': '.mkv',
    'video/x-msvideo': '.avi',
}


def exif_rotated_image(path=None):
    """Return a QImage transformed according to its EXIF orientation tag."""
    if not path:
        return QtGui.QImage()

    img = QtGui.QImage(path)
    if img.isNull():
        return img

    try:
        with open(path, 'rb') as f:
            exifimg = exif.Image(f)
        if 'orientation' in exifimg.list_all():
            orientation = exifimg.orientation
        else:
            return img
    except (plum.exceptions.UnpackError, NotImplementedError, ValueError, Exception):
        return img

    transform = QtGui.QTransform()
    if orientation == exif.Orientation.TOP_RIGHT:
        return img.mirrored(horizontal=True, vertical=False)
    if orientation == exif.Orientation.BOTTOM_RIGHT:
        transform.rotate(180)
        return img.transformed(transform)
    if orientation == exif.Orientation.BOTTOM_LEFT:
        return img.mirrored(horizontal=False, vertical=True)
    if orientation == exif.Orientation.LEFT_TOP:
        transform.rotate(90)
        return img.transformed(transform).mirrored(horizontal=True, vertical=False)
    if orientation == exif.Orientation.RIGHT_TOP:
        transform.rotate(90)
        return img.transformed(transform)
    if orientation == exif.Orientation.RIGHT_BOTTOM:
        transform.rotate(270)
        return img.transformed(transform).mirrored(horizontal=True, vertical=False)
    if orientation == exif.Orientation.LEFT_BOTTOM:
        transform.rotate(270)
        return img.transformed(transform)

    return img


def _has_media_extension(url_str):
    if not url_str or url_str.startswith('data:'):
        return True
    parsed = parse.urlparse(url_str)
    ext = os.path.splitext(parsed.path)[1].lower()
    return ext in MEDIA_URL_EXTENSIONS


def _guess_extension_from_bytes(data, url_str='', content_type=''):
    ct = (content_type or '').split(';')[0].strip().lower()
    if ct in CONTENT_TYPE_EXT_MAP:
        return CONTENT_TYPE_EXT_MAP[ct]
    if data.startswith(b'\x89PNG\r\n\x1a\n'):
        return '.png'
    if data.startswith(b'\xff\xd8\xff'):
        return '.jpg'
    if data.startswith((b'GIF87a', b'GIF89a')):
        return '.gif'
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return '.webp'
    if len(data) > 12 and data[4:8] == b'ftyp':
        return '.mp4'
    if data.startswith(b'\x1a\x45\xdf\xa3'):
        return '.webm'
    parsed_ext = os.path.splitext(parse.urlparse(url_str).path)[1].lower()
    if parsed_ext in MEDIA_URL_EXTENSIONS:
        return parsed_ext
    return '.img'


def _infer_referer(url_str, explicit_referer=None):
    if explicit_referer and explicit_referer.startswith(('http://', 'https://')):
        return explicit_referer
    parsed = parse.urlparse(url_str)
    host = (parsed.netloc or '').lower()
    parts = host.split('.')
    if len(parts) >= 2:
        root_domain = '.'.join(parts[-2:])
        if root_domain in CDN_REFERER_MAP:
            return CDN_REFERER_MAP[root_domain]
    if parsed.scheme and parsed.netloc:
        return f'{parsed.scheme}://{parsed.netloc}/'
    return 'https://www.google.com/'


def unwrap_redirect_media_url(url_str):
    """Unwrap Google Images / Bing Images wrapper links to the direct image URL."""
    if not url_str or not url_str.startswith(('http://', 'https://')):
        return url_str
    parsed = parse.urlparse(url_str)
    qs = parse.parse_qs(parsed.query)
    for key in ('imgurl', 'mediaurl', 'url'):
        if key in qs and qs[key]:
            candidate = qs[key][0]
            if candidate.startswith(('http://', 'https://')) and _has_media_extension(candidate):
                return candidate
    return url_str


def _best_url_from_srcset(srcset_val):
    """Pick the highest-resolution URL from an HTML img srcset attribute."""
    if not srcset_val:
        return None
    best_url = None
    best_score = -1.0
    for entry in srcset_val.split(','):
        tokens = entry.strip().split()
        if not tokens:
            continue
        u = tokens[0]
        score = 1.0
        if len(tokens) > 1:
            desc = tokens[1].lower()
            m = re.match(r'^(\d+(?:\.\d+)?)(w|x)$', desc)
            if m:
                val = float(m.group(1))
                score = val * (1000.0 if m.group(2) == 'x' else 1.0)
        if score >= best_score:
            best_score = score
            best_url = u
    return best_url


def extract_media_urls_from_html(html_text, base_url=None):
    """Extract direct video or image URLs from a dragged browser HTML snippet."""
    if not html_text:
        return []
    results = []
    try:
        root = etree.HTML(html_text)
        if root is None:
            return []
        # 1. Check <video src="..."> and <video><source src="..."></video>
        for vid in root.xpath('//video'):
            src = vid.get('src')
            if src:
                results.append(parse.urljoin(base_url, src) if base_url else src)
            for source_el in vid.xpath('.//source'):
                s_src = source_el.get('src')
                if s_src:
                    results.append(parse.urljoin(base_url, s_src) if base_url else s_src)

        # 2. Check <img srcset="..." src="...">
        for img in root.xpath('//img'):
            best = (
                img.get('data-src')
                or _best_url_from_srcset(img.get('srcset'))
                or img.get('src')
            )
            if best:
                resolved = parse.urljoin(base_url, best) if base_url else best
                results.append(resolved)
    except Exception as e:
        logger.debug(f'Failed parsing dragged HTML: {e}')
    return results


def decode_data_uri(data_uri):
    """Decode a data:image/...;base64,... URI into raw bytes and extension."""
    if not data_uri.startswith('data:'):
        return None, None
    try:
        header, payload = data_uri.split(',', 1)
        mime_part = header[5:].split(';')[0].strip().lower()
        if ';base64' in header.lower():
            raw = base64.b64decode(payload)
        else:
            raw = parse.unquote_to_bytes(payload)
        ext = _guess_extension_from_bytes(raw, content_type=mime_part)
        return raw, ext
    except Exception as e:
        logger.debug(f'Failed decoding data URI: {e}')
        return None, None


def capture_mime_drop_bundle(mimedata):
    """Snapshot all useful browser & OS drag-and-drop representations on the
    GUI thread before QDropEvent finishes.

    Returns a list of source dicts or local path/QUrl entries consumable by
    ``load_images``.
    """
    raw_fallback_bytes = None
    for fmt in (
        'application/x-qt-windows-mime;value="FileContents"',
        'image/webp',
        'image/gif',
        'image/png',
        'image/jpeg',
    ):
        if mimedata.hasFormat(fmt):
            b = bytes(mimedata.data(fmt))
            if b:
                raw_fallback_bytes = b
                break

    fallback_qimage = QtGui.QImage()
    if mimedata.hasImage():
        img_data = mimedata.imageData()
        if img_data is not None:
            fallback_qimage = QtGui.QImage(img_data)

    html_text = mimedata.html() if mimedata.hasHtml() else ''
    urls = list(mimedata.urls()) if mimedata.hasUrls() else []

    # Local files -> pass straight through without web wrapping
    if urls and all(u.isLocalFile() for u in urls):
        return urls

    url_strings = []
    page_referer = None
    for u in urls:
        if u.isLocalFile():
            url_strings.append(u)
            continue
        s = u.toString() or bytes(u.toEncoded()).decode('utf-8', errors='replace')
        if s:
            unwrapped = unwrap_redirect_media_url(s)
            if unwrapped != s and page_referer is None:
                page_referer = s
            url_strings.append(unwrapped)

    html_media_urls = extract_media_urls_from_html(
        html_text,
        base_url=url_strings[0] if (url_strings and isinstance(url_strings[0], str)) else None,
    )

    chosen_targets = []
    if url_strings:
        first = url_strings[0]
        if isinstance(first, str) and not _has_media_extension(first) and html_media_urls:
            # User dragged an <img> wrapped inside an <a href="page"> link!
            page_referer = first
            chosen_targets = html_media_urls
        else:
            chosen_targets = url_strings
    elif html_media_urls:
        chosen_targets = html_media_urls

    if not chosen_targets:
        if raw_fallback_bytes or not fallback_qimage.isNull():
            return [{
                'url': None,
                'referer': page_referer,
                'raw_bytes': raw_fallback_bytes,
                'fallback_qimage': fallback_qimage,
            }]
        return []

    items = []
    for idx, target in enumerate(chosen_targets):
        if not isinstance(target, str):
            items.append(target)
        else:
            items.append({
                'url': target,
                'referer': page_referer,
                'raw_bytes': raw_fallback_bytes if idx == 0 else None,
                'fallback_qimage': fallback_qimage if idx == 0 else QtGui.QImage(),
            })
    return items


def _http_fetch_bytes(url_str, referer=None):
    """Download URL bytes with modern browser headers and curl fallback."""
    ref = _infer_referer(url_str, referer)
    headers = {
        'User-Agent': BROWSER_USER_AGENT,
        'Accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,video/*,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
        'Referer': ref,
    }

    try:
        req = request.Request(url_str, headers=headers)
        with request.urlopen(req, timeout=15) as resp:
            content_type = resp.headers.get('Content-Type', '')
            data = resp.read()
            if data:
                return data, content_type
    except URLError as e:
        logger.debug(f'urllib download failed for {url_str} ({e}); trying curl fallback')
    except Exception as e:
        logger.debug(f'urllib unexpected error for {url_str}: {e}')

    # Fallback to OS curl (uses native Schannel/SecureTransport TLS fingerprint)
    curl_bin = shutil.which('curl.exe') or shutil.which('curl')
    if curl_bin:
        creationflags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
        try:
            res = subprocess.run(
                [
                    curl_bin, '-sSL', '--max-time', '15',
                    '-H', f'User-Agent: {BROWSER_USER_AGENT}',
                    '-H', f'Referer: {ref}',
                    '-H', f'Accept: {headers["Accept"]}',
                    url_str,
                ],
                capture_output=True,
                timeout=18,
                creationflags=creationflags,
            )
            if res.returncode == 0 and res.stdout:
                return res.stdout, ''
        except Exception as e:
            logger.debug(f'curl fallback failed for {url_str}: {e}')

    return None, ''


def _resolve_page_embedded_image(html_bytes, page_url):
    """If a dragged URL returned an HTML web page (e.g. Pinterest/ArtStation
    artwork page), look for og:image / og:video or primary <img> tag.
    """
    try:
        root = etree.HTML(html_bytes)
        if root is None:
            return None
        for prop in ('og:video:secure_url', 'og:video', 'og:image:secure_url', 'og:image', 'twitter:image'):
            nodes = root.xpath(f'//meta[@property="{prop}" or @name="{prop}"]')
            if nodes and nodes[0].get('content'):
                return parse.urljoin(page_url, nodes[0].get('content'))
        imgs = root.xpath('//img[@src]')
        if imgs:
            return parse.urljoin(page_url, imgs[0].get('src'))
    except Exception as e:
        logger.debug(f'HTML og:image extraction failed: {e}')
    return None


def download_or_decode_web_item(spec):
    """Resolve a web URL or captured browser drop dict into either:
    * ('playable', persistent_local_filepath) for videos & animated GIFs/WebPs
    * ('image', QImage, source_label) for static images
    """
    from beeref.video import is_playable_media

    if isinstance(spec, dict):
        url_str = spec.get('url')
        referer = spec.get('referer')
        raw_bytes = spec.get('raw_bytes')
        fallback_qimage = spec.get('fallback_qimage', QtGui.QImage())
    else:
        url_str = (
            spec if isinstance(spec, str)
            else (spec.toString() or bytes(spec.toEncoded()).decode('utf-8', errors='replace'))
        )
        url_str = unwrap_redirect_media_url(url_str)
        referer = None
        raw_bytes = None
        fallback_qimage = QtGui.QImage()

    content_type = ''
    data = None

    if url_str and url_str.startswith('data:'):
        data, ext_hint = decode_data_uri(url_str)
        content_type = ext_hint or ''
    elif url_str and url_str.startswith(('http://', 'https://')):
        data, content_type = _http_fetch_bytes(url_str, referer=referer)
        # If the server returned an HTML page (e.g. Pinterest pin or ArtStation artwork URL),
        # extract its og:image / og:video and fetch the actual media asset!
        ct_lower = (content_type or '').lower()
        if data and ('text/html' in ct_lower or data.lstrip()[:15].lower().startswith((b'<!doctype html', b'<html'))):
            embedded_url = _resolve_page_embedded_image(data, url_str)
            if embedded_url and embedded_url != url_str:
                logger.info(f'Resolved web page {url_str} -> media {embedded_url}')
                data, content_type = _http_fetch_bytes(embedded_url, referer=url_str)
                url_str = embedded_url

    # Fall back to raw FileContents bytes captured directly from the browser drag
    if not data and raw_bytes:
        data = raw_bytes

    if data:
        ext = _guess_extension_from_bytes(data, url_str=url_str or '', content_type=content_type)
        # Persist to session web cache if it could be a video or animated GIF/WebP
        cache_dir = os.path.join(tempfile.gettempdir(), 'DevRef_web_media')
        os.makedirs(cache_dir, exist_ok=True)
        digest = hashlib.sha1(data[:65536] + str(len(data)).encode()).hexdigest()[:16]
        cached_path = os.path.join(cache_dir, f'web_{digest}{ext}')
        if not os.path.exists(cached_path):
            with open(cached_path, 'wb') as f:
                f.write(data)

        if is_playable_media(cached_path):
            return ('playable', cached_path, cached_path)

        img = exif_rotated_image(cached_path)
        if not img.isNull():
            return ('image', img, url_str or cached_path)

        # Remove non-playable file if QImage couldn't decode it either
        try:
            os.remove(cached_path)
        except OSError:
            pass

    # Final fallback: in-memory QImage bitmap directly from browser drag
    if fallback_qimage is not None and not fallback_qimage.isNull():
        return ('image', fallback_qimage, url_str or 'web_drop.png')

    return ('image', QtGui.QImage(), url_str or 'unknown')


def load_image(path):
    """Load a static image from a local file path, QUrl, or web drop dict."""
    if isinstance(path, str):
        if path.startswith(('http://', 'https://', 'data:')):
            kind, payload, label = download_or_decode_web_item(path)
            if kind == 'playable':
                return (QtGui.QImage(payload), payload)
            return (payload, label)
        norm = os.path.normpath(path)
        return (exif_rotated_image(norm), norm)

    if isinstance(path, dict):
        kind, payload, label = download_or_decode_web_item(path)
        if kind == 'playable':
            return (QtGui.QImage(payload), payload)
        return (payload, label)

    if hasattr(path, 'isLocalFile') and path.isLocalFile():
        norm = os.path.normpath(path.toLocalFile())
        return (exif_rotated_image(norm), norm)

    kind, payload, label = download_or_decode_web_item(path)
    if kind == 'playable':
        return (QtGui.QImage(payload), payload)
    return (payload, label)
