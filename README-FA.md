<div align="center">

<a href="https://github.com/SirBNL/reflex/releases/tag/v1.0.0">
  <picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme-hero-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/readme-hero-light.svg" />
  <img src="assets/readme-hero-dark.svg" width="100%" alt="Reflex" />
</picture>
</a>

[اجرای دمو](#اجرای-دمو) &nbsp;·&nbsp; [نتایج](#نتایج) &nbsp;·&nbsp; [راهنمای انگلیسی](README.md) &nbsp;·&nbsp; [نسخهٔ ۱](https://github.com/SirBNL/reflex/releases/tag/v1.0.0)

</div>

<div dir="rtl">

# Reflex

ریفـلکس یک کتابخانهٔ پایتون برای تصمیم‌های تکراری ایجنت‌هاست. مثلاً اگر ایجنت پشتیبانی باید درخواست جدید رو به صف درست بفرسته، Reflex از نتیجه‌های مستقلاً تأییدشده قانون یاد می‌گیره و وقتی شواهد کافی باشه، همون تصمیم رو محلی می‌گیره.

بعضی پیشنهادها با بودجه‌ای که خودت تعیین می‌کنی دوباره بررسی می‌شن. اگر تأییدکننده با یک پیشنهاد مخالفت کنه، Reflex مسیر مورد اختلاف رو موقتاً کنار می‌ذاره و بعد از دریافت شواهد تازه، اجازهٔ استفاده ازش رو برمی‌گردونه. اجرای عمل همیشه دست برنامهٔ تو می‌مونه.

## اجرای دمو

</div>

```bash
python -m reflex_decisions demo --plain
```

<div dir="rtl">

دمو از ریشهٔ مخزن با پایتون ۳٫۱۲ اجرا می‌شه و به کلید API نیاز نداره. می‌بینی یک استثنای پنهان چطور چند پاسخ اشتباه می‌سازه، حسابرسی کجا اختلاف رو پیدا می‌کنه و قانون چطور بعد از تأیید دوباره فعال می‌شه.

</div>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/readme-lifecycle-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/readme-lifecycle-light.svg" />
  <img src="assets/readme-lifecycle-dark.svg" width="100%" alt="سه مرحله از دموی آفلاین مسیریابی و اصلاح قانون" />
</picture>

<div dir="rtl">

## نتایج

در ارزیابی شبیه‌سازی‌شده‌ی **۳۴٬۰۱۸ تصمیم**، Reflex بعد از حساب کردن هزینهٔ آموزش و حسابرسی، **۴۲٫۴۸٪** فراخوانی کمتری نسبت به حالت فراخوانی دائمی داشت. در یک آزمایش جداگانه، خطاهای یک استثنای تکرارشونده از ۳۰۰ به ۳۶ رسید. استثناهای نادر همچنان می‌تونن از حسابرسی رد بشن. این اعداد دربارهٔ هزینهٔ واقعی مدل‌ها یا آمادگی برای استفادهٔ عملیاتی چیزی رو تضمین نمی‌کنن.

برای اتصال به برنامهٔ خودت با حالت سایه شروع کن. در این حالت تصمیم نهایی دست ایجنت می‌مونه و می‌تونی پیشنهاد Reflex رو کنارش بررسی کنی.

</div>

[شروع و نصب](docs/quickstart.md) &nbsp;·&nbsp; [راهنمای اتصال](docs/integrations.md) &nbsp;·&nbsp; [نتایج کامل](reports/V1.md) &nbsp;·&nbsp; [لایسنس MIT](LICENSE)
