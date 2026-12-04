# P-Meet — Python meeting system

A desktop meeting application written in Python: a custom asyncio server,
TCP control/chat, an authenticated UDP media relay, and a Tkinter client.
Includes room management, JPEG video, PCM audio, screen sharing and automatic
reconnection. All meeting traffic passes through the server.

Built as an educational networking project for trusted local networks.
UDP media is not encrypted. Physical three-device camera/microphone validation
and real packet captures remain to be completed; the included report covers
60 automated local tests. See [architecture](docs/ARCHITECTURE.md),
[protocol](docs/PROTOCOL.md), [test results](docs/test-results.md), and
[contributing](CONTRIBUTING.md). Documentation below is in Persian.

**License:** [MIT](LICENSE) · **Maintainer:** [enmina](https://github.com/enmina)

## Quick start

Requires Python 3.11–3.14 with Tkinter. Run from the repository root:

```bash
python -m venv .venv
# Windows: .venv\Scripts\python.exe -m pip install -r requirements.txt
.venv/bin/python -m pip install -r requirements.txt
python -m pmeet.server --host 0.0.0.0
```

In a second terminal, start the desktop client using the environment's Python:

```bash
# Windows: .venv\Scripts\python.exe -m pmeet.client --host 127.0.0.1
.venv/bin/python -m pmeet.client --host 127.0.0.1
```

For another device, replace `127.0.0.1` with the server's reachable LAN address.
Choose a display name and shared room code. Microphone and camera start off.
Windows shortcuts and full installation instructions follow below.

## راهنمای فارسی

سرور و کلاینت این پروژه هر دو با Python نوشته شده‌اند. کلاینت دسکتاپ از Tkinter استفاده می‌کند. کنترل و چت روی TCP و صدا، تصویر و اشتراک صفحه روی UDP منتقل می‌شوند. تمام ترافیک جلسه از سرور نوشته‌شده در همین پروژه عبور می‌کند؛ کلاینت‌ها هیچ اتصال مستقیمی به یکدیگر ندارند.

## شروع سریع در ویندوز

پیش‌نیاز: Python 3.11 تا 3.14 به همراه Tcl/Tk و pip. این نسخه روی Windows و Python 3.14 آزمایش شده است. هنگام نصب Python، گزینه Tcl/Tk را نگه دارید. برای گفتگو از هدفون استفاده کنید؛ حذف اکو پیاده‌سازی نشده است.

در پوشه همین README، یک بار اجرا کنید:

```powershell
.\install.cmd
```

روی دستگاه سرور:

```powershell
.\start_server.cmd --host 0.0.0.0 --capacity 8
```

روی هر دستگاه شرکت‌کننده:

```powershell
.\start_client.cmd --host 192.168.1.10
```

`192.168.1.10` فقط مثال است؛ IP واقعی دستگاه سرور را وارد کنید. پورت پیش‌فرض TCP برابر `8765` و UDP برابر `8766` است. در صورت نمایش درخواست فایروال، دسترسی لازم را خودتان برای شبکه آزمایش تنظیم کنید. برنامه تنظیمات فایروال و حریم خصوصی سیستم را تغییر نمی‌دهد.

نام نمایشی و کد اتاق مشترک را وارد کنید و Join meeting را بزنید. نام هر نفر در اتاق باید یکتا باشد. ایجاد اتاق خودکار است. New code کد تصادفی می‌سازد و Copy invite آدرس سرور، پورت و کد را کپی می‌کند. این دعوت متن قابل کپی است؛ لینک مرورگری نیست.

میکروفن و دوربین در شروع خاموش‌اند. Mic off و Camera off را برای فعال‌کردن بزنید. تصویر خودتان در کاشی شما نمایش داده می‌شود. بدون دوربین یا مجوز ضبط نیز ورود و چت کار می‌کند. Share screen نمایشگر اصلی را می‌فرستد؛ Stop sharing ضبط صفحه را متوقف و به وضعیت قبلی دوربین برمی‌گردد. فقط یک نفر می‌تواند صفحه را به اشتراک بگذارد. برای خروج از Leave استفاده کنید.

## نصب و اجرای دستی

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m pmeet.server --host 0.0.0.0
.venv\Scripts\python.exe -m pmeet.client --host 127.0.0.1
```

دو دستور آخر را در دو ترمینال جدا اجرا کنید. سرور به هیچ کتابخانه بیرونی نیاز ندارد و با `python -m pmeet.server` نیز اجرا می‌شود. وابستگی‌های requirements برای کلاینت رسانه هستند.

نسخه دقیق کتابخانه‌های استفاده‌شده در آزمون Windows/Python 3.14 در `requirements-tested-windows-py314.txt` ثبت شده است. برای سایر نسخه‌ها از `requirements.txt` استفاده کنید تا pip نسخه سازگار را انتخاب کند.

در Linux/macOS:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pmeet.server --host 0.0.0.0
.venv/bin/python -m pmeet.client --host 192.168.1.10
```

در Linux ممکن است نصب بسته‌های سیستم `python3-tk` و `libportaudio2` لازم باشد. ضبط صفحه با MSS روی نشست گرافیکی سازگار با آن اجرا می‌شود؛ سازگاری Wayland و مجوز Screen Recording در macOS باید روی همان سیستم بررسی شود. اجرای Linux/macOS در این محیط تأیید نشده است.

## اجرای سه فاز

فاز اول، کلاینت متنی بدون نیاز به وابستگی رسانه:

```powershell
python -m pmeet.server
python -m pmeet.text_client --host 127.0.0.1 --name Ali --room NET1405
```

دستورهای کنسول: `/members` و `/leave`؛ سایر متن‌ها به عنوان چت ارسال می‌شوند.

فاز دوم، کلاینت گرافیکی:

```powershell
.venv\Scripts\python.exe -m pmeet.client --host 192.168.1.10 --room NET1405
```

فاز سوم، تست و ثبت ترافیک: [راهنمای آزمون شبکه](docs/NETWORK-TESTING.md). نتایج خودکار قابل بازتولید در [گزارش تست](docs/test-results.md) قرار دارند.

## انتخاب دستگاه

فهرست دستگاه‌های صدا:

```powershell
.venv\Scripts\python.exe -m sounddevice
```

انتخاب پیش از اجرا:

```powershell
.venv\Scripts\python.exe -m pmeet.client --host 192.168.1.10 --camera 0 --input-device 1 --output-device 3
```

شماره‌ها را از سیستم خودتان بگیرید. مقدار پیش‌فرض صدا، دستگاه پیش‌فرض سیستم است؛ `--camera` شماره دوربین OpenCV است. تغییر دستگاه حین جلسه در رابط پیاده‌سازی نشده است.

## تنظیمات سرور و آزمون شبکه ضعیف

```powershell
python -m pmeet.server --port 8765 --media-port 8766 --capacity 4 --timeout 12
python -m pmeet.server --loss 0.05 --delay-ms 100 --media-kbps 1500
```

ظرفیت از ۴ تا ۳۲ قابل تنظیم است؛ پیش‌فرض ۸ نفر است. timeout پیش‌فرض ۱۲ ثانیه و فاصله بررسی قطع حداکثر یک ثانیه است. کلاینت حداکثر هر دو ثانیه ping می‌فرستد. اتصال مجدد با فاصله‌های حدود ۰٫۵، ۱، ۲، ۴، ۸ ثانیه و jitter انجام می‌شود.

گزینه‌های شبکه ضعیف روی UDP خروجی سرور اثر دارند: افت تصادفی، تأخیر ثابت و سقف سراسری پهنای باند با token bucket و حذف بسته اضافه. این شبیه‌سازی، اندازه‌گیری یک لینک فیزیکی یا جایگزین کامل tc netem نیست. مقدار صفر هر گزینه آن را غیرفعال می‌کند.

## امنیت و محدودیت‌های واقعی

این نسخه برای پروژه آموزشی و شبکه محلی مورد اعتماد است. UDP با توکن تصادفی ۱۲۸ بیتی و تطابق IP با اتصال کنترلی احراز می‌شود، اما محتوای رسانه رمزگذاری نشده است. در حالت معمول کنترل TCP هم رمزگذاری نمی‌شود. توکن رسانه فرستنده هنگام رله به دیگران حذف می‌شود. این توکن‌ها جای حساب کاربری یا رمز اتاق نیستند.

TLS اختیاری برای کنترل و چت:

```powershell
python -m pmeet.server --cert server.crt --key server.key
.venv\Scripts\python.exe -m pmeet.client --host meeting.example.test --ca ca.crt
```

گواهی معتبر برای نام میزبان مورد استفاده لازم است؛ کلاینت بررسی نام و زنجیره گواهی را انجام می‌دهد. TLS رسانه UDP را رمزگذاری نمی‌کند. برای انتشار عمومی، رمزگذاری و کنترل ازدحام رسانه و احراز هویت قوی‌تر باید اضافه شود.

صدا PCM16 تک‌کاناله 16kHz و تصویر JPEG حداکثر ۱۰ فریم بر ثانیه است؛ تصویر دوربین حداکثر 640×360 و صفحه 960×540 است. بافر صدا محدود است و بسته‌های تصویر ناقص/قدیمی حذف می‌شوند. همگام‌سازی دقیق لب و صدا، حذف اکو، تصحیح خطای رسانه و تنظیم خودکار کیفیت وجود ندارد. اشتراک صدای سیستم، پیام خصوصی، رمز/قفل اتاق و رابط فارسی راست‌به‌چپ از امکانات امتیازیِ پیاده‌سازی‌نشده‌اند. فعال‌بودن میکروفن فرستنده از وضعیت سرور مشخص می‌شود و گوینده فعال در گیرنده با انرژی PCM برجسته می‌شود.

چت فقط در حافظه و تا ۵۰ پیام نگه داشته می‌شود و با خالی‌شدن اتاق حذف می‌شود. این پروژه ضبط جلسه یا ذخیره دائمی ندارد.

## تست و پیش‌نمایش

```powershell
.venv\Scripts\python.exe tools/run_checks.py
.venv\Scripts\python.exe -m pmeet.client --demo
```

دستور اول تست‌های شبکه، پروتکل، رسانه و رابط را اجرا و گزارش JSON/Markdown را از نتیجه واقعی همان اجرا تولید می‌کند. تست رابط به محیط گرافیکی نیاز دارد. تست‌های رسانه در صورت نصب‌نبودن NumPy/Pillow با وضعیت SKIP مشخص می‌شوند. حالت demo فقط پیش‌نمایش است و دستگاه یا اتصال شبکه باز نمی‌کند.

![پیش‌نمایش جلسه](docs/preview-meeting.png)

## مسیر مطالعه کد

| فایل | مسئولیت |
|---|---|
| `pmeet/protocol.py` | اعتبارسنجی، پیام JSON، هدر UDP، بافر تجمیع قطعات |
| `pmeet/server.py` | اتاق‌ها، حضور، چت، heartbeat، رله و شبیه‌سازی اختلال |
| `pmeet/transport.py` | TCP/UDP کلاینت، اتصال مجدد و توکن‌ها |
| `pmeet/media.py` | دریافت/ضبط دوربین و صفحه، ضبط و ترکیب صدا |
| `pmeet/client.py` | صفحه ورود، شبکه کاشی‌ها، کنترل رسانه و چت |
| `pmeet/text_client.py` | خروجی مستقل فاز اول |
| `tests/` | تست‌های قابل بازتولید |
| `tools/` | اجرای آزمون، ضبط و تحلیل ترافیک |

توضیح گام‌به‌گام در [راهنمای کد](docs/CODE-WALKTHROUGH.md)، جدول پیام‌ها در [پروتکل](docs/PROTOCOL.md)، نمودارها و محاسبات در [معماری](docs/ARCHITECTURE.md) و پوشش نیازمندی‌ها در [جدول تطبیق](docs/REQUIREMENTS.md) آمده‌اند.

## وضعیت تحویل

کد و تست‌های محلی آماده‌اند. تصاویر پیش‌نمایش مربوط به حالت demo هستند. آزمایش واقعی همزمان دوربین/میکروفن روی حداقل سه دستگاه و فایل‌های ضبط ترافیک آن شبکه در این محیط انجام نشده‌اند؛ مراحل تکمیل در راهنمای شبکه و فایل `docs/manual-results.csv` مشخص شده است. نبود Wireshark/Npcap مانع تهیه pcap واقعی در این رایانه بود. هیچ نتیجه یا فایل ترافیک ساختگی به عنوان آزمون واقعی درج نشده است.
