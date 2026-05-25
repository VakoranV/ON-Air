# ON AİR Discord Bot

ON AİR, Kick/Twitch/YouTube yayıncılarını kontrol eder ve biri yayına girince belirlediğin Discord kanalına otomatik duyuru atar.

Hazır ayarlar:

- Sunucu: `1364641319456346143`
- Duyuru kanalı: `1506265235701366804`
- Mesajda `@everyone` açık
- Yayıncı listesi: `config/streamers.json`
- Bot durumu anlık aktif yayın sayısını gösterir: `1 aktif yayın`, `2 aktif yayın` gibi.

## Kurulum

```powershell
git clone https://github.com/VakoranV/ON-Air.git ON-Air
cd ON-Air
npm install
Copy-Item .env.example .env
notepad .env
npm run check
npm start
```

`.env` içinde en az bunu doldur:

```env
DISCORD_TOKEN=discord_bot_tokenin
```

Kick için ekstra anahtar gerekmez.

Twitch kontrolü istiyorsan Twitch Developer Console üzerinden uygulama açıp bunları doldur:

```env
TWITCH_CLIENT_ID=
TWITCH_CLIENT_SECRET=
```

YouTube kontrolü istiyorsan Google Cloud üzerinden YouTube Data API v3 anahtarı açıp bunu doldur:

```env
YOUTUBE_API_KEY=
```

## Botu Discord'a ekleme

Discord Developer Portal'da botun adını `ON AİR` yap. Botu sunucuya eklerken şu izinler gerekli:

- View Channel
- Send Messages
- Embed Links
- Mention @everyone
- Use Slash Commands

Botun rolü, duyuru kanalında `@everyone` atabilecek seviyede olmalı. Aksi halde mesaj gider ama herkese bildirim düşmeyebilir.

## Yayıncı listesini güncelleme

İki yol var.

Discord içinden:

```text
/yayinci-ekle ad:zemvera platform:kick link:https://kick.com/zemvera
/yayinci-sil platform:kick link:https://kick.com/zemvera
/yayinci-liste
/yayin-kontrol
```

Dosyadan:

`config/streamers.json` dosyasını düzenle, sonra botu yeniden başlat.

Örnek:

```json
{
  "name": "ornek",
  "platform": "kick",
  "url": "https://kick.com/ornek",
  "enabled": true
}
```

Platform değerleri: `kick`, `twitch`, `youtube`.

YouTube için en sağlam link biçimi `https://www.youtube.com/channel/UC...` veya `https://www.youtube.com/@kanaladi`.

## VDS hızlı çalıştırma

Windows VDS kullanıyorsan [INSTALL_WINDOWS_VDS.md](INSTALL_WINDOWS_VDS.md) dosyasını izle.

PM2 kullanıyorsan:

```powershell
npm install -g pm2
npm run pm2:start
npm run pm2:logs
pm2 save
```

Direkt VDS'e yapıştırmalık kurulum:

```powershell
cd C:\bots
git clone https://github.com/VakoranV/ON-Air.git ON-Air

cd C:\bots\ON-Air
npm install
Copy-Item .env.example .env
notepad .env

npm install -g pm2
pm2 start ecosystem.config.cjs
pm2 save
pm2 logs on-air-bot
```

## Kontrol komutları

```powershell
npm run check
npm run doctor
```

`npm run doctor`, `.env` eksiklerini ve platform anahtarlarını gösterir.
