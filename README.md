# ON Air

English: A Python bot that watches Kick and Twitch and posts a Discord message when a listed channel goes live.

Kick ve Twitch yayınları açılınca Discord'da duyuru geçer. İzlenecek yayıncılar `.env` içindeki `STREAMERS` alanına yazılır.

## Çalıştırma

Python 3.11 veya daha yeni bir sürüm yeter.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python bot.py --check
python bot.py
```

Windows'ta sanal ortamı `.venv\Scripts\activate` ile aç.

`--self-check` yerel kontrolleri çalıştırır, ağa çıkmaz. `--check` ayarları okuyup bir tur bakar.

Duyuru kanalı `bot.py` içinde tek bir kanala sabit. `.env` içindeki `ANNOUNCE_CHANNEL_ID` bu kanalla aynı olmalı, yoksa bot açılmaz. Token ve Twitch anahtarları yalnızca `.env` içinde durur.

systemd birimi: `onair.service`.

## Lisans

MIT. Metin `LICENSE` dosyasında.
