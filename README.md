# مُحوّل · Muhawwil

مُحوّل برنامج محلي لويندوز لتحويل الملفات وضغطها وتحرير الصور والفيديو. يشمل سجل التحويلات وعجلة اختصارات على سطح المكتب وفي مستكشف الملفات. يدعم العربية والإنجليزية.

## التنزيل

حمّل `Muhawwil-1.1.0-Setup-x64.exe` من صفحة Releases. يدعم Windows 10 و11 بمعمارية x64. يثبّت Windows مكوّن WebView2 من Microsoft عند الحاجة. تتطلب بعض تحويلات المستندات تثبيت [LibreOffice](https://www.libreoffice.org/download/download-libreoffice/) بشكل منفصل.

## المصدر والبناء

يتضمن المستودع كود التطبيق والواجهة والعجلة ومصدر المثبّت. راجع [تراخيص التبعيات ومصادرها](THIRD-PARTY-NOTICES.md). ثبّت تبعيات Python من `requirements.txt` و`requirements-expanded.txt` للتطوير. يحتاج دعم SVG إلى Node وحزمة Sharp، ويحتاج دعم الفيديو والصوت إلى FFmpeg وffprobe على PATH أو داخل `.engines/ffmpeg/bin`.

لتجهيز المثبت على Windows، كوّن مجلد payload فيه ملفات `app` و`public` و`desktop.py` والتراخيص، وتبعيات Python في `.deps`، وPython مع Tk في `runtime/python`، وNode مع Sharp في `runtime/node`، وFFmpeg في `.engines/ffmpeg`. مرّر المجلد إلى `installer/build-installer.ps1` مع مسار `makensis.exe`، ومثبّت WebView2 الموقّع من Microsoft، ومسار مجلد بناء جديد. ينشئ السكربت المثبّت وبصمة SHA‑256.

## الترخيص

كود مُحوّل الأصلي متاح بترخيص [GNU AGPL‑3.0](LICENSE). كل مكتبة ومحرك مرفق يتبع ترخيصه الموضح في [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
