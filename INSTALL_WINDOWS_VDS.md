# Windows VDS Kurulum

Bu akış Windows VDS/RDP için hazırlandı.

## 1. Gerekli kurulumlar

VDS'e şunları kur:

- Git for Windows
- Node.js 20 veya üzeri

Sonra PowerShell aç.

## 2. Botu indir

```powershell
cd C:\
mkdir bots
cd C:\bots
git clone https://github.com/VakoranV/ON-Air.git ON-Air
cd ON-Air
npm install
```

## 3. Ayar dosyasını doldur

```powershell
Copy-Item .env.example .env
notepad .env
```

En az şunu doldur:

```env
DISCORD_TOKEN=discord_bot_tokenin
```

Twitch için `TWITCH_CLIENT_ID` ve `TWITCH_CLIENT_SECRET`, YouTube için `YOUTUBE_API_KEY` girmen gerekir.

## 4. Test et

```powershell
npm run check
npm run doctor
npm start
```

Bot açılınca Discord'da `/yayinci-liste` komutunu dene.

## 5. VDS açılınca otomatik başlat

```powershell
npm run windows:task
```

Logları görmek için:

```powershell
npm run windows:logs
```

PM2 ile direkt kurmak istersen:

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

## 6. Güncelleme

Yeni kod gelirse:

```powershell
cd C:\bots\ON-Air
git fetch origin
git reset --hard origin/main
npm install
npm run check
pm2 restart on-air-bot
```

Bot zaten PM2 ile çalışıyorsa `pm2 restart on-air-bot` komutunu kullanabilirsin.
