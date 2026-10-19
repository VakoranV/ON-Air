#!/usr/bin/env python3
"""ON Air — yayın açılınca Discord duyurusu.

Güvenilen tek girdi .env dosyasıdır. Kick ve Twitch yanıtlarındaki başlık,
isim, kategori ve görsel adresleri güvenilmez kabul edilir.
"""

from __future__ import annotations

import asyncio
import ipaddress
import json
import logging
import os
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path
from urllib.parse import parse_qsl, quote, urlencode, urlparse, urlunparse

import aiohttp
import discord
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
LOG_DIR = ROOT / "logs"
STATE_PATH = DATA_DIR / "state.json"
ENV_PATH = ROOT / ".env"

KICK_COLOR = 0x53FC18
TWITCH_COLOR = 0x9146FF
MAX_BODY_BYTES = 1_000_000
MAX_STATE_BYTES = 1_000_000
MAX_STREAMERS = 25
MAX_ANNOUNCEMENTS_PER_TICK = 3
KICK_LOGIN_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{1,24}$")
TWITCH_LOGIN_RE = re.compile(r"^[a-z0-9_]{4,25}$")
STREAM_ID_RE = re.compile(r"^[A-Za-z0-9:_-]{1,80}$")
TOKEN_RE = re.compile(r"[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{4,}\.[A-Za-z0-9_-]{20,}")
MENTION_RE = re.compile(
    r"@(?:everyone|here)\b|<@[!&]?\d+>|<#\d+>|<a?:[A-Za-z0-9_]{2,32}:\d+>",
    re.IGNORECASE,
)

KICK_IMAGE_HOSTS = frozenset(
    {
        "images.kick.com",
        "files.kick.com",
        "stream.kick.com",
        "clips.kick.com",
        "media.kick.com",
    }
)
TWITCH_IMAGE_HOSTS = frozenset(
    {
        "static-cdn.jtvnw.net",
        "static.twitchcdn.net",
        "clips-media-assets2.twitch.tv",
        "vod-secure.twitch.tv",
    }
)
KICK_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/128.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json",
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "https://kick.com/",
    "Origin": "https://kick.com",
}

log = logging.getLogger("onair")
REDACTOR = None


class SecretRedactor(logging.Filter):
    def __init__(self) -> None:
        super().__init__()
        self._secrets: list[str] = []

    def add(self, secret: str) -> None:
        cleaned = secret.strip()
        if len(cleaned) >= 8 and cleaned not in self._secrets:
            self._secrets.append(cleaned)

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        redacted = message
        for secret in self._secrets:
            redacted = redacted.replace(secret, "[gizli]")
        redacted = TOKEN_RE.sub("[gizli]", redacted)
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Streamer:
    platform: str
    login: str

    @property
    def key(self) -> str:
        return f"{self.platform}:{self.login}"


@dataclass(frozen=True)
class LiveStream:
    streamer: Streamer
    display_name: str
    title: str
    url: str
    stream_id: str
    category: str | None
    viewers: int | None
    thumbnail: str | None
    avatar: str | None

    @property
    def platform_label(self) -> str:
        return "Kick" if self.streamer.platform == "kick" else "Twitch"

    @property
    def color(self) -> int:
        return KICK_COLOR if self.streamer.platform == "kick" else TWITCH_COLOR


@dataclass(frozen=True)
class Settings:
    token: str
    channel_id: int
    mention_everyone: bool
    streamers: tuple[Streamer, ...]
    twitch_client_id: str
    twitch_client_secret: str
    poll_seconds: int


def setup_logging() -> SecretRedactor:
    os.umask(0o077)
    secure_dir(LOG_DIR)
    secure_dir(DATA_DIR)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    redactor = SecretRedactor()
    stream = logging.StreamHandler()
    stream.setFormatter(formatter)
    stream.addFilter(redactor)
    file_handler = RotatingFileHandler(
        LOG_DIR / "onair.log",
        maxBytes=1_000_000,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(redactor)
    root.handlers.clear()
    root.addHandler(stream)
    root.addHandler(file_handler)
    logging.getLogger("discord").setLevel(logging.WARNING)
    logging.getLogger("discord.http").setLevel(logging.WARNING)
    tighten(LOG_DIR / "onair.log")
    return redactor


def secure_dir(path: Path) -> None:
    if path.is_symlink():
        raise ConfigError(f"{path.name} symlink olamaz.")
    path.mkdir(parents=True, exist_ok=True)
    if not path.is_dir() or path.is_symlink():
        raise ConfigError(f"{path.name} dizin değil.")
    resolved = path.resolve()
    if ROOT.resolve() not in resolved.parents and resolved != ROOT.resolve():
        raise ConfigError(f"{path.name} proje dışına çıkıyor.")
    os.chmod(path, 0o700)


def tighten(path: Path) -> None:
    if not path.exists() or path.is_symlink():
        return
    try:
        os.chmod(path, 0o600)
    except PermissionError:
        if path.stat().st_mode & 0o077:
            raise ConfigError(f"{path.name} başkaları tarafından okunabilir.") from None


def assert_inside_root(path: Path) -> Path:
    if path.is_symlink():
        raise ConfigError(f"{path.name} symlink olamaz.")
    resolved = path.resolve()
    root = ROOT.resolve()
    if resolved != root and root not in resolved.parents:
        raise ConfigError(f"{path.name} proje dışına çıkıyor.")
    return resolved


def sanitize_plain(value: object, limit: int, fallback: str) -> str:
    text = str(value or "")
    text = "".join(ch for ch in text if ch.isprintable() and ch not in "\u200b\u200c\u200d\ufeff")
    text = MENTION_RE.sub("", text)
    text = " ".join(text.split()).strip()
    if not text:
        text = fallback
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def escape_content(text: str) -> str:
    escaped = discord.utils.escape_mentions(text)
    escaped = discord.utils.escape_markdown(escaped)
    return re.sub(r"([\[\]()])", r"\\\1", escaped)


def safe_login(platform: str, login: str) -> str:
    cleaned = login.strip().lstrip("@").lower()
    pattern = {"kick": KICK_LOGIN_RE, "twitch": TWITCH_LOGIN_RE}.get(platform)
    if pattern is None or not pattern.fullmatch(cleaned):
        raise ConfigError(
            f"Geçersiz yayıncı adı: {platform}:{login!r}. Yalnızca harf, rakam ve alt çizgi."
        )
    return cleaned


def safe_viewers(value: object) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    if value < 0:
        return None
    return min(value, 10_000_000)


def safe_stream_id(value: object) -> str:
    text = str(value or "")
    if STREAM_ID_RE.fullmatch(text):
        return text
    return "live"


def safe_https_url(url: object, hosts: frozenset[str]) -> str | None:
    if not isinstance(url, str):
        return None
    raw = url.strip()
    if not raw or len(raw) > 500 or any(ord(ch) < 33 or ord(ch) == 127 for ch in raw):
        return None
    try:
        parsed = urlparse(raw)
    except ValueError:
        return None
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme != "https" or parsed.username or parsed.password:
        return None
    if host not in hosts or parsed.port not in (None, 443):
        return None
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        return None
    path = parsed.path or "/"
    if not path.startswith("/") or "\\" in path:
        return None
    query = urlencode(parse_qsl(parsed.query, keep_blank_values=False), doseq=True)
    return urlunparse(("https", host, path, "", query, ""))


def with_cache_bust(url: str) -> str:
    parsed = urlparse(url)
    pairs = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=False) if key != "t"]
    pairs.append(("t", str(int(datetime.now(timezone.utc).timestamp()))))
    return urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", urlencode(pairs), ""))


def public_url(streamer: Streamer) -> str:
    login = quote(streamer.login, safe="")
    if streamer.platform == "kick":
        return f"https://kick.com/{login}"
    return f"https://www.twitch.tv/{login}"


def image_hosts(platform: str) -> frozenset[str]:
    return KICK_IMAGE_HOSTS if platform == "kick" else TWITCH_IMAGE_HOSTS


def should_announce(previous: object) -> bool:
    return not (isinstance(previous, dict) and previous.get("live") is True)


def _parse_streamers(raw: str, default_platform: str | None = None) -> list[Streamer]:
    found: list[Streamer] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if ":" in part:
            platform, login = part.split(":", 1)
            platform = platform.strip().lower()
        elif default_platform:
            platform, login = default_platform, part
        else:
            platform, login = "kick", part
        found.append(Streamer(platform, safe_login(platform, login)))
    return found


def load_settings() -> Settings:
    if ENV_PATH.exists():
        assert_inside_root(ENV_PATH)
        tighten(ENV_PATH)
        load_dotenv(ENV_PATH, override=False)
    token = os.getenv("DISCORD_TOKEN", "").strip()
    channel_raw = os.getenv("ANNOUNCE_CHANNEL_ID", "").strip()
    if not token:
        raise ConfigError("DISCORD_TOKEN boş.")
    if token in sys.argv or any(token in arg for arg in sys.argv):
        raise ConfigError("Token komut satırına yazılamaz.")
    if not re.fullmatch(r"\d{17,20}", channel_raw):
        raise ConfigError("ANNOUNCE_CHANNEL_ID geçersiz.")
    if channel_raw != "1506265235701366804":
        raise ConfigError("Duyuru kanalı yalnızca 1506265235701366804 olabilir.")

    streamers = _parse_streamers(os.getenv("STREAMERS", ""))
    streamers += _parse_streamers(os.getenv("KICK_STREAMERS", ""), "kick")
    streamers += _parse_streamers(os.getenv("TWITCH_STREAMERS", ""), "twitch")
    unique: dict[str, Streamer] = {}
    for item in streamers:
        unique.setdefault(item.key, item)
    if not unique:
        raise ConfigError("STREAMERS boş. Örnek: kick:yayinci,twitch:yayinci")
    if len(unique) > MAX_STREAMERS:
        raise ConfigError(f"En fazla {MAX_STREAMERS} yayıncı izlenebilir.")

    twitch_id = os.getenv("TWITCH_CLIENT_ID", "").strip()
    twitch_secret = os.getenv("TWITCH_CLIENT_SECRET", "").strip()
    if any(item.platform == "twitch" for item in unique.values()) and (
        not twitch_id or not twitch_secret
    ):
        raise ConfigError("Twitch yayıncıları için TWITCH_CLIENT_ID ve TWITCH_CLIENT_SECRET gerekli.")
    if twitch_id and not re.fullmatch(r"[A-Za-z0-9]{10,80}", twitch_id):
        raise ConfigError("TWITCH_CLIENT_ID geçersiz.")

    try:
        poll_seconds = int(os.getenv("POLL_INTERVAL_SECONDS", "40"))
    except ValueError as exc:
        raise ConfigError("POLL_INTERVAL_SECONDS sayı olmalı.") from exc
    poll_seconds = min(3600, max(20, poll_seconds))
    mention = os.getenv("MENTION_EVERYONE", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    return Settings(
        token=token,
        channel_id=int(channel_raw),
        mention_everyone=mention,
        streamers=tuple(unique.values()),
        twitch_client_id=twitch_id,
        twitch_client_secret=twitch_secret,
        poll_seconds=poll_seconds,
    )


def load_state() -> dict:
    if not STATE_PATH.exists():
        return {"streams": {}}
    assert_inside_root(STATE_PATH)
    if STATE_PATH.stat().st_size > MAX_STATE_BYTES:
        log.warning("state.json boyutu sınırı aştı, yok sayılıyor.")
        return {"streams": {}}
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, UnicodeError):
        log.warning("state.json okunamadı, sıfırdan başlanıyor.")
        return {"streams": {}}
    if not isinstance(data, dict) or not isinstance(data.get("streams"), dict):
        return {"streams": {}}
    clean: dict[str, dict[str, object]] = {}
    for key, value in data["streams"].items():
        if not isinstance(key, str) or not isinstance(value, dict):
            continue
        if not re.fullmatch(r"kick:[a-z0-9][a-z0-9_-]{1,24}|twitch:[a-z0-9_]{4,25}", key):
            continue
        clean[key] = {
            "live": value.get("live") is True,
            "stream_id": safe_stream_id(value.get("stream_id")),
        }
    return {"streams": clean}


def save_state(state: dict) -> None:
    secure_dir(DATA_DIR)
    assert_inside_root(STATE_PATH)
    payload = json.dumps(state, ensure_ascii=False, indent=2).encode("utf-8")
    if len(payload) > MAX_STATE_BYTES:
        raise ConfigError("state.json yazılacak veri çok büyük.")
    temp = DATA_DIR / "state.tmp"
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    fd = os.open(temp, flags, 0o600)
    try:
        os.write(fd, payload)
        os.fsync(fd)
    finally:
        os.close(fd)
    os.replace(temp, STATE_PATH)
    tighten(STATE_PATH)


async def read_json(response: aiohttp.ClientResponse) -> dict:
    if response.status in {301, 302, 303, 307, 308}:
        raise RuntimeError(f"yönlendirme reddedildi ({response.status})")
    raw = await response.content.read(MAX_BODY_BYTES + 1)
    if len(raw) > MAX_BODY_BYTES:
        raise RuntimeError("yanıt çok büyük")
    if response.status != 200:
        raise RuntimeError(f"HTTP {response.status}")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("JSON okunamadı") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("yanıt nesne değil")
    return payload


class KickClient:
    def __init__(self, session: aiohttp.ClientSession) -> None:
        self.session = session

    async def fetch(self, streamer: Streamer) -> LiveStream | None:
        login = quote(streamer.login, safe="")
        urls = (
            f"https://kick.com/api/v2/channels/{login}",
            f"https://kick.com/api/v1/channels/{login}",
        )
        last_error = "yanıt yok"
        for url in urls:
            async with self.session.get(url, headers=KICK_HEADERS, allow_redirects=False) as response:
                if response.status == 404:
                    log.warning("Kick kanalı yok: %s", streamer.login)
                    return None
                try:
                    payload = await read_json(response)
                except RuntimeError as exc:
                    last_error = str(exc)
                    continue
            return _kick_live(streamer, payload)
        raise RuntimeError(f"Kick {streamer.login} {last_error}")


def _kick_live(streamer: Streamer, payload: dict) -> LiveStream | None:
    if "slug" not in payload and "id" not in payload and "livestream" not in payload:
        raise RuntimeError("Kick yanıtı kanal değil")
    live = payload.get("livestream")
    if live is None:
        return None
    if not isinstance(live, dict) or live.get("is_live") is False:
        return None
    user = payload.get("user") if isinstance(payload.get("user"), dict) else {}
    title = sanitize_plain(live.get("session_title") or live.get("title"), 180, "Başlıksız yayın")
    categories = live.get("categories") or live.get("category") or []
    category_raw = None
    if isinstance(categories, list) and categories and isinstance(categories[0], dict):
        category_raw = categories[0].get("name")
    elif isinstance(categories, dict):
        category_raw = categories.get("name")
    category = sanitize_plain(category_raw, 80, "") if category_raw else None
    hosts = image_hosts("kick")
    thumbnail = safe_https_url(_thumbnail_url(live.get("thumbnail")), hosts)
    avatar = safe_https_url(user.get("profile_pic") or payload.get("profile_pic"), hosts)
    return LiveStream(
        streamer=streamer,
        display_name=sanitize_plain(user.get("username") or streamer.login, 64, streamer.login),
        title=title,
        url=public_url(streamer),
        stream_id=safe_stream_id(live.get("id")),
        category=category or None,
        viewers=safe_viewers(live.get("viewer_count") if live.get("viewer_count") is not None else live.get("viewers")),
        thumbnail=thumbnail,
        avatar=avatar,
    )


def _thumbnail_url(thumb: object) -> str | None:
    if isinstance(thumb, dict):
        url = thumb.get("url") or thumb.get("src")
        return url if isinstance(url, str) else None
    if isinstance(thumb, str):
        return thumb
    return None


class TwitchClient:
    def __init__(self, session: aiohttp.ClientSession, client_id: str, client_secret: str) -> None:
        self.session = session
        self.client_id = client_id
        self.client_secret = client_secret
        self._token = ""
        self._expires = datetime.now(timezone.utc)
        self._users: dict[str, tuple[datetime, dict]] = {}

    async def _app_token(self) -> str:
        if self._token and datetime.now(timezone.utc) < self._expires:
            return self._token
        async with self.session.post(
            "https://id.twitch.tv/oauth2/token",
            data={
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "grant_type": "client_credentials",
            },
            allow_redirects=False,
        ) as response:
            body = await read_json(response)
        token = body.get("access_token")
        if not isinstance(token, str) or not token:
            raise RuntimeError("Twitch token alınamadı")
        expires_in = body.get("expires_in")
        seconds = expires_in if isinstance(expires_in, int) and not isinstance(expires_in, bool) else 3600
        self._token = token
        self._expires = datetime.now(timezone.utc) + timedelta(seconds=max(60, seconds - 60))
        return self._token

    async def _headers(self) -> dict[str, str]:
        return {
            "Client-ID": self.client_id,
            "Authorization": f"Bearer {await self._app_token()}",
        }

    async def _user(self, login: str) -> dict | None:
        cached = self._users.get(login)
        if cached and datetime.now(timezone.utc) < cached[0]:
            return cached[1]
        async with self.session.get(
            "https://api.twitch.tv/helix/users",
            headers=await self._headers(),
            params={"login": login},
            allow_redirects=False,
        ) as response:
            body = await read_json(response)
        users = body.get("data")
        if not isinstance(users, list):
            raise RuntimeError("Twitch kullanıcı yanıtı geçersiz")
        if not users or not isinstance(users[0], dict):
            log.warning("Twitch kanalı yok: %s", login)
            return None
        self._users[login] = (datetime.now(timezone.utc) + timedelta(hours=6), users[0])
        return users[0]

    async def fetch(self, streamer: Streamer) -> LiveStream | None:
        user = await self._user(streamer.login)
        if user is None:
            return None
        async with self.session.get(
            "https://api.twitch.tv/helix/streams",
            headers=await self._headers(),
            params={"user_login": streamer.login},
            allow_redirects=False,
        ) as response:
            body = await read_json(response)
        streams = body.get("data")
        if not isinstance(streams, list):
            raise RuntimeError("Twitch yayın yanıtı geçersiz")
        if not streams or not isinstance(streams[0], dict):
            return None
        live = streams[0]
        if str(live.get("user_login") or "").lower() != streamer.login:
            raise RuntimeError("Twitch farklı kanal döndürdü")
        hosts = image_hosts("twitch")
        thumb = safe_https_url(str(live.get("thumbnail_url") or "").replace("{width}", "1280").replace("{height}", "720"), hosts)
        return LiveStream(
            streamer=streamer,
            display_name=sanitize_plain(live.get("user_name") or streamer.login, 64, streamer.login),
            title=sanitize_plain(live.get("title"), 180, "Başlıksız yayın"),
            url=public_url(streamer),
            stream_id=safe_stream_id(live.get("id")),
            category=sanitize_plain(live.get("game_name"), 80, "") or None,
            viewers=safe_viewers(live.get("viewer_count")),
            thumbnail=thumb,
            avatar=safe_https_url(user.get("profile_image_url"), hosts),
        )


def build_announcement(live: LiveStream, mention_everyone: bool) -> tuple[str, discord.Embed]:
    lines = [
        f"**{escape_content(live.display_name)}** yayını açtı — {escape_content(live.title)}",
        live.url,
    ]
    content = "\n".join(lines)
    if mention_everyone:
        content = f"@everyone\n{content}"
    if len(content) > 1800:
        raise ConfigError("Duyuru metni çok uzun.")

    embed = discord.Embed(
        title=live.title[:256],
        url=live.url,
        color=discord.Color(live.color),
        timestamp=datetime.now(timezone.utc),
    )
    author: dict[str, str] = {"name": f"{live.display_name} yayında"[:256], "url": live.url}
    if live.avatar:
        author["icon_url"] = live.avatar
    embed.set_author(**author)
    if live.thumbnail:
        embed.set_image(url=with_cache_bust(live.thumbnail))
    embed.add_field(name="Platform", value=live.platform_label, inline=True)
    embed.add_field(name="Kategori", value=live.category or "—", inline=True)
    embed.add_field(name="İzleyici", value=format_viewers(live.viewers), inline=True)
    embed.add_field(name="Yayın", value=live.url, inline=False)
    embed.set_footer(text="ON Air")
    return content, embed


def format_viewers(viewers: int | None) -> str:
    if viewers is None:
        return "—"
    return f"{viewers:,}".replace(",", ".")


def new_session() -> aiohttp.ClientSession:
    timeout = aiohttp.ClientTimeout(total=20, connect=8, sock_read=12)
    connector = aiohttp.TCPConnector(ssl=True, limit=10)
    return aiohttp.ClientSession(timeout=timeout, connector=connector, trust_env=False)


class OnAir(discord.Client):
    def __init__(self, settings: Settings) -> None:
        super().__init__(
            intents=discord.Intents.none(),
            allowed_mentions=discord.AllowedMentions.none(),
            max_messages=None,
            member_cache_flags=discord.MemberCacheFlags.none(),
            chunk_guilds_at_startup=False,
        )
        self.settings = settings
        self.session: aiohttp.ClientSession | None = None
        self.kick: KickClient | None = None
        self.twitch: TwitchClient | None = None
        self._task: asyncio.Task | None = None

    async def setup_hook(self) -> None:
        self.session = new_session()
        self.kick = KickClient(self.session)
        if self.settings.twitch_client_id:
            self.twitch = TwitchClient(
                self.session,
                self.settings.twitch_client_id,
                self.settings.twitch_client_secret,
            )
        self._task = asyncio.create_task(self._loop())

    async def close(self) -> None:
        if self._task:
            self._task.cancel()
        if self.session and not self.session.closed:
            await self.session.close()
        await super().close()

    async def on_ready(self) -> None:
        log.info("Discord bağlandı: %s", self.user)

    async def _channel(self) -> discord.TextChannel:
        channel = self.get_channel(self.settings.channel_id)
        if channel is None:
            channel = await self.fetch_channel(self.settings.channel_id)
        if not isinstance(channel, discord.TextChannel):
            raise RuntimeError("Hedef kanal metin kanalı değil.")
        if channel.id != self.settings.channel_id or channel.guild is None:
            raise RuntimeError("Hedef kanal doğrulanamadı.")
        return channel

    async def _announce(self, live: LiveStream) -> None:
        content, embed = build_announcement(live, self.settings.mention_everyone)
        channel = await self._channel()
        mentions = discord.AllowedMentions(
            everyone=self.settings.mention_everyone,
            users=False,
            roles=False,
            replied_user=False,
        )
        await channel.send(content=content, embed=embed, allowed_mentions=mentions)
        log.info("Duyuru gitti: %s", live.streamer.key)

    async def _poll_one(self, streamer: Streamer) -> LiveStream | None:
        assert self.kick is not None
        if streamer.platform == "kick":
            return await self.kick.fetch(streamer)
        assert self.twitch is not None
        return await self.twitch.fetch(streamer)

    async def _tick(self) -> None:
        state = load_state()
        streams: dict = state.setdefault("streams", {})
        changed = False
        announced = 0
        allowed = {item.key for item in self.settings.streamers}
        for key in list(streams):
            if key not in allowed:
                streams.pop(key, None)
                changed = True
        for streamer in self.settings.streamers:
            try:
                live = await self._poll_one(streamer)
            except Exception:
                log.exception("Sorgu başarısız, durum korunuyor: %s", streamer.key)
                continue
            previous = streams.get(streamer.key)
            if live is None:
                if isinstance(previous, dict) and previous.get("live") is True:
                    streams[streamer.key] = {"live": False, "stream_id": "live"}
                    changed = True
                    log.info("Yayın kapandı: %s", streamer.key)
                continue
            if not should_announce(previous):
                continue
            if announced >= MAX_ANNOUNCEMENTS_PER_TICK:
                continue
            try:
                await self._announce(live)
            except Exception:
                log.exception("Duyuru gönderilemedi: %s", streamer.key)
                continue
            streams[streamer.key] = {"live": True, "stream_id": live.stream_id}
            changed = True
            announced += 1
        if changed:
            save_state(state)

    async def _loop(self) -> None:
        await self.wait_until_ready()
        names = ", ".join(item.key for item in self.settings.streamers)
        log.info("İzlenen yayıncılar: %s", names)
        while not self.is_closed():
            await self._tick()
            await asyncio.sleep(self.settings.poll_seconds)


async def check_once(settings: Settings) -> None:
    async with new_session() as session:
        kick = KickClient(session)
        twitch = None
        if settings.twitch_client_id:
            twitch = TwitchClient(session, settings.twitch_client_id, settings.twitch_client_secret)
        for streamer in settings.streamers:
            try:
                client = kick if streamer.platform == "kick" else twitch
                if client is None:
                    raise RuntimeError("Twitch istemcisi yok")
                live = await client.fetch(streamer)
            except Exception as exc:
                print(f"{streamer.key}: HATA {exc}")
                continue
            if live is None:
                print(f"{streamer.key}: çevrimdışı")
            else:
                print(f"{streamer.key}: CANLI | {live.display_name} | {live.title} | {live.url}")


def self_check() -> None:
    safe_login("kick", "yayinci_1")
    safe_login("kick", "yayin-ci")
    safe_login("twitch", "abcd")
    for platform, login in (
        ("kick", "../etc"),
        ("kick", "a/b"),
        ("kick", "foo bar"),
        ("kick", "a"),
        ("twitch", "ab"),
        ("twitch", "-abc"),
        ("youtube", "abcd"),
    ):
        try:
            safe_login(platform, login)
        except ConfigError:
            continue
        raise AssertionError(f"kabul edilmemeliydi: {platform}:{login}")

    hosts = KICK_IMAGE_HOSTS
    assert safe_https_url("https://images.kick.com/a.png", hosts)
    assert safe_https_url("https://evil.com/a.png", hosts) is None
    assert safe_https_url("https://images.kick.com.evil.com/a.png", hosts) is None
    assert safe_https_url("https://evil.com@images.kick.com/a.png", hosts) is None
    assert safe_https_url("http://images.kick.com/a.png", hosts) is None
    assert safe_https_url("https://images.kick.com/a.png\nhttps://evil.com", hosts) is None
    assert safe_https_url("https://user:pass@images.kick.com/a.png", hosts) is None

    poisoned = sanitize_plain("@everyone @here <@123> <#1> [tikla](https://evil.test) selam", 180, "yok")
    assert "@everyone" not in poisoned.lower()
    assert "<@" not in poisoned
    assert "selam" in poisoned

    streamer = Streamer("kick", "yayinci")
    live = LiveStream(
        streamer=streamer,
        display_name=poisoned,
        title=poisoned,
        url=public_url(streamer),
        stream_id="live",
        category="Sohbet",
        viewers=12,
        thumbnail="https://images.kick.com/a.png",
        avatar=None,
    )
    content, embed = build_announcement(live, True)
    assert content.startswith("@everyone\n")
    assert content.lower().count("@everyone") == 1
    assert "https://kick.com/yayinci" in content
    assert "](https://evil.test)" not in content
    assert embed.url == "https://kick.com/yayinci"
    assert should_announce(None) is True
    assert should_announce({"live": False}) is True
    assert should_announce({"live": True}) is False
    assert safe_stream_id("başlık\n@everyone") == "live"
    assert safe_viewers(True) is None
    assert safe_viewers(-1) is None
    assert safe_viewers(15) == 15


def main() -> None:
    if "--self-check" in sys.argv:
        self_check()
        print("self-check ok")
        return
    global REDACTOR
    REDACTOR = setup_logging()
    try:
        settings = load_settings()
    except ConfigError as exc:
        log.error("%s", exc)
        sys.exit(1)
    REDACTOR.add(settings.token)
    REDACTOR.add(settings.twitch_client_secret)
    if "--check" in sys.argv:
        asyncio.run(check_once(settings))
        return
    OnAir(settings).run(settings.token, log_handler=None)


if __name__ == "__main__":
    main()
