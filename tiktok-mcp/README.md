# TikTok MCP (lokal)

Claude-a çətir.az TikTok hesabında video və şəkil paylaşmağa, qaralama göndərməyə və statistikaya baxmağa imkan verən lokal MCP server. Rəsmi Login Kit OAuth v2, Content Posting API və Display API istifadə olunur.

## Alətlər

| Alət | Nə edir | Paylaşır? |
|---|---|---|
| `get_account_info` | Hesab adı, izləyici, bəyənmə və video sayı | Xeyr |
| `list_recent_videos` | Son ictimai videolar və statistika; `limit=10`, səhifələmə ilə maks. 1000 | Xeyr |
| `get_creator_info` | İcazəli görünürlük, maksimum müddət, şərh/duet/stitch məhdudiyyətləri | Xeyr |
| `publish_video` | Lokal MP4 yükləyir və nəticəni gözləyir | **Bəli** |
| `upload_video_draft` | Videonu TikTok inbox-a göndərir; paylaşımı tətbiqdə özün tamamlayırsan | Xeyr, qaralama göndərir |
| `publish_photos` | Təsdiqlənmiş domendən 1–35 şəkil paylaşır | **Bəli** |
| `get_post_status` | `publish_id` üzrə status, xəta səbəbi və varsa post ID | Xeyr |
| `refresh_access_token` | Tokenləri yeniləyir və `.env`-ə yazır; məxfi dəyər qaytarmır | Xeyr |

Claude paylaşmazdan əvvəl hesab adını, mətni, medianı və seçilən görünürlüyü göstərib təsdiq istəməlidir. `privacy_level` boşdursa, icazəli ən məhdud seçim götürülür (`SELF_ONLY` varsa, o seçilir). Öz seçimini açıq yazmaq üçün əvvəl `get_creator_info` çağır.

## Qurulum

### 1. TikTok Developer app
TikTok interfeysi dəyişə bilər; düymələrin adları bir az fərqli görünə bilər.

1. [TikTok for Developers](https://developers.tiktok.com/) saytında daxil ol, **Manage apps → Connect an app / Create app** ilə app yarat.
2. **Login Kit** və **Content Posting API** əlavə et; Content Posting API-də **Direct Post** seçimini aktivləşdir. Hesab statistikası və video siyahısı üçün **Display API** də əlavə et.
3. Bu scope-ları əlavə et: `user.info.basic`, `user.info.stats`, `video.list`, `video.upload`, `video.publish`.
4. Login Kit-də **Desktop** platformasını seç və Redirect URI-ni dəqiq qeydiyyata al: `http://localhost:3455/callback/`. Son `/` də daxil olmaqla qurulumdakı ilə eyni olmalıdır. Web platformasından istifadə edirsənsə, qeydiyyatlı HTTPS callback URL yaz.
5. **Sandbox → Target users / Test users** bölməsində çətir.az hesabını əlavə et və hesabla icazəni təsdiqlə. Test istifadəçisi üçün portalda verilən təlimatı tamamla.
6. App-in **Credentials / Basic information** hissəsində **Client Key** və **Client Secret**-i tap. Sandbox və production məlumatlarını qarışdırma.

**Audit olunmamış app yalnız `SELF_ONLY` ilə direct-post edə bilər; TikTok hesabının özü də private olmalıdır.** İctimai paylaşım üçün Developer Portal-da Content Posting API / Direct Post audit müraciəti verilir: app məlumatları, istifadə ssenarisi və media önizləməsi, hesab adı, görünürlük/qarşılıqlı əlaqə seçimi, açıq razılıq axınını göstərən demo tələb olunur. Təsdiqi TikTok verir. [Qaydalara görə](https://developers.tiktok.com/doc/content-sharing-guidelines) yalnız özünün və ya komandanın hesablarına yükləyən daxili utilitlər Direct Post üçün qəbul edilən istifadə ssenarisi deyil. Bu lokal server üçün ictimai paylaşım auditinin təsdiqlənəcəyini güman etmə; həmçinin bu serverdəki avtomatik görünürlük seçimi audit üçün tələb olunan əl ilə seçim interfeysini əvəz etmir.

### 2. Açarları və hesabı qoşmaq

```bash
cd tiktok-mcp
uv sync
uv run python setup.py
```

Skript Client Key və Client Secret-i gizli soruşur, Redirect URI-ni göstərir və giriş linki yaradır. Linki aç, düzgün TikTok hesabını seç, icazələri ver. Brauzerdəki tam qayıdış URL-ini skriptə yapışdır. Lokal callback serveri işə düşmür: localhost səhifəsində bağlantı xətası görünsə də, ünvan sətrindəki `?code=...&state=...` olan tam URL-i kopyala. Tək `code` yazsan, skript qayıdış URL-indəki `state` dəyərini ayrıca soruşur və yoxlayır. Hər iki giriş gizlidir. Desktop PKCE avtomatik əlavə edilir.

Tokenlər və bitmə vaxtları atomik olaraq `.env` faylına yazılır, fayl icazəsi `600` olur, sonra hesab adı ilə yoxlanılır. `.env` və giriş/qayıdış linklərini heç kimə göndərmə. `.env.example` yalnız boş nümunədir; real açarları README-yə və ya MCP konfiqurasiyasına yazma.

### 3. Claude-a qoşmaq

Server `.mcp.json` faylında `tiktok` adı ilə qeydiyyatdadır. Yeni sessiya aç, serveri aktivləşdir və yaz: “TikTok hesab məlumatlarımı göstər”.

## Bilmək lazım olanlar

- **Token müddəti:** ənənəvi v2 nümunələrində access token ~24 saat, refresh token ~365 gündür. [Cari token sənədi](https://developers.tiktok.com/doc/oauth-user-access-token-management) 2 saat / 180 gün göstərir; [refresh nümunəsi](https://developers.tiktok.com/docs/en/oauth-refresh-a-user-access-token) hələ 24 saat / 365 gün qaytarır. Server həmişə cavabdakı `expires_in` və `refresh_expires_in` dəyərlərini əsas götürür. API çağırışından əvvəl access token-in bitməsinə 120 saniyə qalıbsa, yenilənir; yeni refresh token və hər iki Unix bitmə vaxtı `.env`-ə saxlanır. Tokenlər ləğv olunubsa və ya refresh token bitibsə, `setup.py`-ı yenidən işlət. Server bağlı olanda fon işi yoxdur; növbəti çağırışda yenilənir. Eyni qovluq üçün bir server prosesi işlət; qurulum zamanı əvvəlki prosesi dayandır və sonra yenidən aç.
- **Trend səsi:** `upload_video_draft` istifadə et. TikTok tətbiqində inbox bildirişini aç, trend musiqisini əlavə et, sonra paylaşımı tamamla. Direct Post video üçün tətbiqin səs seçimi ekranını açmır.
- **Şəkillər:** yalnız public HTTPS URL qəbul edilir. Developer Portal-da həmin domenin və ya URL prefix-in sahibliyini təsdiqlə (URL properties / domain verification). Sadəcə internetdə açılan şəkil linki kifayət etmir; lokal fayl və təsdiqlənməmiş CDN linki işləməz. TikTok şəkli `PULL_FROM_URL` ilə özü götürür; yönləndirməsiz birbaşa JPEG/WebP URL istifadə et. Hər şəkil maks. 20 MB, 1080p. Server domenin təsdiqini TikTok-a yoxlatdırır; lokal olaraq faylı endirmir.
- **Video:** lokal `.mp4`, boş olmayan, maks. 4 GiB. Hissələr ardıcıl göndərilir; 5–64 MiB hissə qaydası və son hissənin qalıq baytları nəzərə alınır. `ffprobe` `/opt/homebrew/bin`, `~/.local/bin` və ya PATH-də varsa, müddət paylaşmazdan əvvəl creator limitinə qarşı yoxlanır; yoxdursa bu yoxlama ötürülür. Qaralama üçün 600 saniyə limiti yoxlanır. Formatı MP4/H.264 hazırlamaq məsləhətdir.
- **Görünürlük və qarşılıqlı əlaqə:** icazəli seçimlər təzə creator məlumatından yoxlanır; hesabda bağlı olan şərh/duet/stitch açıla bilməz. Audit məhdudiyyətini TikTok tətbiq edir. Video caption maks. 2200, şəkil başlığı 90, açıqlaması 4000 UTF-16 vahididir. Bu versiyada kommersiya/AI açıqlaması üçün ayrıca parametrlər yoxdur; belə məzmunun açıqlamasını TikTok tətbiqində tamamla.
- **Nəticə və limitlər:** ən çox 10 dəqiqə status gözlənir. `FAILED` nəticəsi `fail_reason` ilə qaytarılır. Vaxt bitsə, eyni medianı yenidən paylaşmadan `get_post_status(publish_id)` ilə yoxla. Private post üçün post ID qaytarılmaya bilər; ictimai postun ID-si moderasiyadan sonra gəlir. TikTok gündəlik və dəqiqəlik limitlər tətbiq edir; avtomatik təkrar paylaşım edilmir.

## Lokal test

```bash
uv run pytest -q
uv run python -c "import server"
uv run mcp dev server.py
```

Testlər yalnız saxta tokenlər və `httpx.MockTransport` ilə işləyir; real hesab çağırışı və yükləmə etmir. `.env` boş olsa belə import və MCP `tools/list` işləyir; hesab əməliyyatları `setup.py` işlətməyi bildirir.

Rəsmi istinadlar: [Desktop Login Kit](https://developers.tiktok.com/doc/login-kit-desktop), [video Direct Post](https://developers.tiktok.com/doc/content-posting-api-reference-direct-post), [hissəli yükləmə](https://developers.tiktok.com/doc/content-posting-api-media-transfer-guide), [şəkil paylaşımı](https://developers.tiktok.com/doc/content-posting-api-reference-photo-post), [creator məlumatı](https://developers.tiktok.com/doc/content-posting-api-reference-query-creator-info), [status](https://developers.tiktok.com/doc/content-posting-api-reference-get-video-status), [Display API](https://developers.tiktok.com/doc/display-api-overview).
