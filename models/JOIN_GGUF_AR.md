# تجميع ملف «عقل الفهم»

GitHub لا يقبل ملفاً أكبر من 2 GB، فقُسم `dst-ai-planner.Q4_K_M.gguf` (2.5 GB) إلى جزأين.
لتجميعه من جديد، داخل مجلد `models` (PowerShell):

```powershell
cmd /c copy /b dst-ai-planner.Q4_K_M.gguf.part00+dst-ai-planner.Q4_K_M.gguf.part01 dst-ai-planner.Q4_K_M.gguf
```

بصمة الملف الكامل (SHA-256) للتحقق: `ea2c24fb0f48323181af4d24fb08f77da0a4b1f240561da23f454d002f06e065`

```powershell
(Get-FileHash dst-ai-planner.Q4_K_M.gguf).Hash.ToLower()
```
