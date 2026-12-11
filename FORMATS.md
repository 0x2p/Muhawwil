# صيغ مُحوّل

كل التحويلات محلية، مع الاسم الأصلي ومجلد الحفظ والسجل. تظهر الصيغ المناسبة للملفات والمحركات الموجودة فقط.

| المجموعة | الإدخال | الإخراج |
|---|---|---|
| الصور | JPG، PNG، WebP، HEIC/HEIF، TIFF، AVIF، BMP، GIF، ICO، SVG | JPG، PNG، WebP، HEIC، TIFF، AVIF، BMP، GIF، ICO، PDF |
| الفيديو | MP4، MOV، MKV، WebM، AVI، WMV، GIF | MP4، MOV، MKV، WebM، AVI، WMV، GIF، MP3 عند وجود صوت |
| الصوت | MP3، M4A، WAV، FLAC، OGG، Opus، AIFF، WMA، AAC | MP3، M4A، WAV، FLAC، OGG، Opus، AIFF، WMA |
| PDF | PDF غير محمي | DOCX، PPTX، XLSX، JPG، PNG، EPUB، TXT، MD |
| المستندات | DOCX، Pages، Markdown، TXT، EPUB، RTF، RTFD، TextClipping، ODT، HTML | DOCX، Markdown، TXT، EPUB، HTML، PDF |
| العروض | PPT، PPTX، ODP | PDF، JPG، PNG |
| الجداول | XLSX، ODS، CSV، TSV، XLS | XLSX، ODS، CSV، TSV، PDF |
| الأرشيفات | ZIP، TAR، TAR.GZ، GZIP، RAR | ZIP، TAR، TAR.GZ، GZIP |
| الترجمة | SRT، VTT | SRT، VTT، TXT دون التوقيت |

## حدود مهمة

- **Pages للإدخال فقط على Windows**؛ لا تصدير إلى Pages. SVG وPPT وXLS وRAR وRTF وRTFD وقصاصات Mac للإدخال ضمن مجموعاتها.
- PDF إلى DOCX قابل للتحرير وقد يختلف التنسيق؛ إلى PPTX يحوّل الصفحات إلى صور داخل الشرائح؛ إلى XLSX يستخرج الجداول والنص. PDF المصوّر يحتاج OCR لاستخراج النص.
- PDF إلى EPUB يحفظ النص المستخرج دون صور PDF وتخطيطه. EPUB وRTFD عند الإدخال يحفظان النص؛ الصور والتنسيقات المركّبة قد لا تنتقل. Markdown دون الصور المضمّنة؛ HTML الناتج يضم الصور داخله.
- RTFD على Windows حزمة ZIP بامتداد .rtfd تحتوي مستند RTF. TextClipping يحتاج النص أو بيانات المورد الأصلية؛ لا يمكن استعادة محتوى قصاصة فارغة نُقلت دون موردها من Mac.
- GZIP ملف واحد؛ TAR.GZ لعدة ملفات. المجلدات الأصلية تُضغط إلى ZIP من العجلة.
- تحويل الصور المتحركة أو TIFF متعدد الصفحات إلى صورة يستخدم الإطار الأول مع ملاحظة في النتيجة؛ مسار الفيديو إلى GIF يحفظ الحركة.
- تبقى حدود 30 ملفًا و64 MiB للملف و256 MiB لإجمالي الطلب و200 صفحة PDF. لا استبدال للأصول أو لنتيجة موجودة بالاسم نفسه.

## إعداد نسخة المصدر على جهاز آخر

على Windows مع Python 3.12 أو أحدث:

```powershell
python tools/install_engines.py
```

يُنزّل FFmpeg 9.0.2 وLibreOffice 26.8.1 من مصادرهما الرسمية مع فحص SHA-256. يُفك Office في .engines دون تثبيت عام، وتضاف المكتبات في .deps. لا اتصال أثناء التحويل بعد الإعداد. **نسخة العمل الحالية جاهزة بالمحركات**؛ ZIP المصدر لا يتضمن المحركات الثنائية أو ملفات المستخدم.

الإصدارات والبصمات في ENGINE-SOURCES.json. تبقى تراخيص المحركات الأصلية معها. المصادر:
- FFmpeg: https://ffmpeg.org/download.html
- LibreOffice: https://www.libreoffice.org/download/
- مرشحات Office: https://help.libreoffice.org/latest/en-US/text/shared/guide/convertfilters.html
- مرجع الصيغ المطلوب: https://www.tangerineformac.com/
