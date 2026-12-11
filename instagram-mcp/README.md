# Instagram MCP (lokal)

Claude-a Instagram biznes hesabında post paylaşmağa və statistikaya baxmağa imkan verən lokal MCP server.

## Alətlər

| Alət | Nə edir | Paylaşır? |
|---|---|---|
| `get_account_info` | Hesab məlumatı: ad, izləyici sayı, post sayı | Xeyr |
| `list_recent_posts` | Son postlar, bəyənmə və şərh sayları | Xeyr |
| `get_post_insights` | Bir postun statistikası: baxış, reach, paylaşım, saxlama | Xeyr |
| `get_account_insights` | Son N günün ümumi statistikası (maks. 30 gün) | Xeyr |
| `get_publishing_limit` | Son 24 saatda neçə post atılıb, limit nədir | Xeyr |
| `upload_media` | Lokal faylı Cloudinary-yə yükləyir və link qaytarır | Xeyr |
| `publish_photo` | Tək şəkil paylaşır | **Bəli** |
| `publish_carousel` | 2–10 şəkil və ya videodan ibarət carousel paylaşır | **Bəli** |
| `publish_reel` | Reels paylaşır | **Bəli** |
| `refresh_access_token` | Token-in müddətini ~60 gün uzadır və `.env`-ə yazır | Xeyr |

Claude paylaşmazdan əvvəl həmişə mətni və şəkli göstərib təsdiq istəyəcək.

## Qurulum

### 1. Instagram hesabı
Instagram tətbiqində: **Parametrlər → Hesab növü və alətlər → Peşəkar hesaba keç** və **Business** və ya **Creator** seç. Bu üsulda Facebook səhifəsi tələb olunmur.

### 2. Meta Developer app
Meta interfeysi tez-tez dəyişir, ona görə düymələrin adları bir az fərqli ola bilər.

1. [developers.facebook.com](https://developers.facebook.com) saytına daxil ol: **My Apps → Create App**.
2. Use case olaraq Instagram-ı seç, məsələn "Manage messaging & content on Instagram".
3. **Instagram → API setup with Instagram login** bölməsinə keç.
4. **Generate access tokens** hissəsində Instagram hesabını əlavə et və daxil ol. App development rejimindədirsə, hesabı əvvəlcə **App roles → Roles → Instagram Testers** bölməsində əlavə edib Instagram-da dəvəti qəbul etməlisən.
5. Bu icazələrin verildiyinə əmin ol:
   - `instagram_business_basic`
   - `instagram_business_content_publish`
   - `instagram_business_manage_insights`
6. Yaranan **access token**-i kopyala. Bu, ~60 gün işləyən uzunmüddətli token-dir.

App-i **development** rejimində saxla. Yalnız öz hesabın üçün App Review lazım deyil.

### 3. Cloudinary (lokal faylları paylaşmaq üçün)
Instagram şəkli yalnız public linkdən qəbul edir. Kompüterdəki faylları paylaşmaq üçün server onları əvvəlcə Cloudinary-yə yükləyir.

1. [cloudinary.com](https://cloudinary.com) saytında pulsuz hesab aç.
2. Dashboard-da **Cloud name**, **API Key** və **API Secret**-i tap.

### 4. `.env` faylı
Bu qovluqda `.env.example` faylını kopyalayıb `.env` adlandır, sonra dəyərləri doldur:

```bash
cp .env.example .env
```

`.env` faylını heç kimə göndərmə. O, `.gitignore`-a əlavə olunub.

### 5. Claude-a qoşmaq
Server layihənin `Umbrella/.mcp.json` faylında artıq qeydiyyatdadır. Yeni sessiya aç və `instagram` serverini təsdiq et. Sonra yoxlamaq üçün Claude-a yaz: "Instagram hesab məlumatlarımı göstər".

## Bilmək lazım olanlar
- **Token müddəti:** token ~60 gün işləyir. Müddət bitməzdən əvvəl Claude-dan "Instagram token-i yenilə" istə. Token ən azı 24 saatlıq olmalı və hələ bitməmiş olmalıdır.
- **Planlaşdırma yoxdur:** Instagram API yalnız dərhal paylaşmağa icazə verir. Planlaşdırma sonrakı versiyada olacaq.
- **Limit:** API ilə gündə məhdud sayda post paylaşmaq olar. `get_publishing_limit` ilə yoxla.
- **Format:** şəkillər avtomatik JPEG-ə çevrilir. Reels üçün MP4, 9:16, 3–90 saniyə tövsiyə olunur.

## Lokal test
```bash
uv run mcp dev server.py
```
