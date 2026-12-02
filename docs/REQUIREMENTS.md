# تطبیق با صورت پروژه

«پیاده‌سازی» با «تأیید سخت‌افزاری» فرق دارد. تست‌های خودکار از socket واقعی localhost و داده رسانه تولیدشده برای آزمون استفاده می‌کنند. فیلم‌برداری واقعی، کیفیت شنیداری، آزادشدن فیزیکی دستگاه و اجرای سه رایانه هنوز باید در محیط مقصد تأیید شوند.

| شناسه | پیاده‌سازی | شواهد / روش تأیید |
|---|---|---|
| F1.1 | ورود نام و کد، ایجاد خودکار | server.join، test_F11_F21_join_snapshot |
| F1.2 | کد تصادفی و کپی کد/دعوت متنی | protocol.new_room، UI Copy invite، test_F12_invite_copy |
| F1.3 | حذف فاصله، تبدیل ارقام، حروف/اعداد لاتین | protocol.room_code، test_F13_normalize |
| F1.4 | خطای نام تکراری، ظرفیت و ورودی | تست duplicate، capacity_four، invalid_join |
| F1.5 | حذف اتاق خالی و منابع | server.remove، test_F15_F71_room_cleanup |
| F1.6 امتیازی | رمز، قفل یا انتظار ورود | پیاده‌سازی نشده |
| F2.1 | snapshot در joined | test_F11_F21_join_snapshot |
| F2.2 | اعلان حضور به همه | test_F22_F23_presence_join_leave |
| F2.3 | حذف اتصال، کاشی، تصویر و بافر صدا | همان تست، test_F23_remove_media_resources و test_F23_removes_tile |
| F2.4 | resume با توکن، جایگزینی و نام یکتا | test_F24_resume_replaces_connection، test_F24_invalid_resume_cannot_hijack |
| F3.1 | PCM/JPEG از رله سرور | test_F31_four_way_udp_relay و تست end-to-end چهار Session؛ دستگاه واقعی هنوز بررسی نشده |
| F3.2 | حداقل چهار عضو | تست ظرفیت و رسانه چهار طرفه |
| F3.3 | ادامه بدون دستگاه، آواتار و پیام خطا | test_device_errors با API سخت‌افزار شبیه‌سازی‌شده، آواتار UI؛ مجوز/سخت‌افزار واقعی نیازمند تست دستی |
| F3.4 | چیدمان خودکار بر اساس تعداد | App.layout، test_F34_grid_does_not_reserve_inactive_rows، پیش‌نمایش مشاهده‌شده |
| F3.5 | نمایش محلی تصویر خود کاربر | frames['self'] و draw_frames؛ دوربین واقعی نیازمند تست دستی |
| F3.6 امتیازی | انتخاب ورودی پیش از جلسه | آرگومان‌های camera/input-device؛ تغییر درون جلسه موجود نیست |
| F3.7 امتیازی | تشخیص گوینده دریافتی با انرژی PCM | test_F37_active_speaker؛ نشانگر خود کاربر بر اساس انرژی محلی اضافه نشده |
| F4.1 | قطع/وصل mic و camera بدون خروج | App.toggle_*، اعلام state؛ تست دکمه با دستگاه واقعی دستی |
| F4.2 | نمایش وضعیت دیگران | test_F42_state_visibility، عنوان کاشی‌ها |
| F5.1 | چت عمومی با نام و زمان سرور | test_F51_F53_chat_literal_and_timestamp |
| F5.2 | سقف ۲۰۰۰ کاراکتر سمت سرور | test_F52_chat_limit |
| F5.3 | درج literal در Text | test_F53_chat_is_literal |
| F5.4 امتیازی | تاریخچه ۵۰ پیام در حافظه | test_F54_large_history_uses_bounded_messages؛ دائمی نیست |
| F5.5 امتیازی | پیام خصوصی | پیاده‌سازی نشده |
| F6.1 | اشتراک نمایشگر اصلی | MSS و JPEG SCREEN، تست end-to-end دریافت SCREEN؛ ضبط واقعی دستی |
| F6.2 | Stop sharing و بازگشت دوربین | قطع screen در App، test_F62_screen_stop و تست end-to-end برگشت VIDEO؛ این کلاینت کنترل اشتراک جداگانه مرورگر/سیستم‌عامل ندارد |
| F6.3 | یک قفل اشتراک در اتاق | test_F63_screen_lock_and_release_on_exit |
| F6.4 امتیازی | صدای سیستم | پیاده‌سازی نشده |
| F7.1 | leave، بستن socket، توقف worker، آزادکردن capture/streams | تست پاک‌سازی اتاق و رابط؛ آزادسازی فیزیکی دستگاه دستی |
| F7.2 | EOF و heartbeat/timeout، انتشار حضور | test_F72_heartbeat_removes_silent_peer و ping_keeps_peer_alive |
| F7.3 | reconnect با backoff و resume | test_F73_client_recovers_without_duplicate و server_restart_recovers |
| F7.4 امتیازی | بازسازی رسانه پس از اتصال مجدد | توکن و UDP registration جدید؛ تغییر Wi-Fi به موبایل آزمایش نشده |
| F8 رابط | ورود، شبکه ویدئو، کنترل و چت | Tkinter و تصاویر preview؛ رابط انگلیسی است |
| فاز ۱ | سرور و کلاینت متنی و پروتکل | text_client.py، PROTOCOL.md |
| فاز ۲ | رسانه و پایداری، محاسبه n نفر | media.py، transport.py، ARCHITECTURE.md |
| فاز ۳ | ابزار ضبط/تحلیل و سناریوهای اختلال | tools، NETWORK-TESTING.md؛ pcap واقعی و سه‌دستگاهی هنوز تولید نشده |

اعتبارسنجی/اندازه/نرخ پیام، جداسازی اتاق، توکن جعلی، صف محدود و افت/تأخیر رسانه تست خودکار دارند. نتیجه دقیق آخرین اجرا در `test-results.json` موجود است. وضعیت NOT_RUN در جدول دستی به معنی انجام‌نشدن آزمون است و نباید به PASS تغییر کند مگر واقعاً اجرا شود.
