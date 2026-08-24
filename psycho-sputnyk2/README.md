# Психо-Супутник (core v8.4)

Психоедукаційний скринінг 18 схем + режими. Не клінічна діагностика.

- Скоринг: `core/payload.py` → `build_report_payload(...)`
- Стейт-машина: `core/state_machine.py`
- Telegram (без оркестрації): `interfaces/telegram/bot.py`
- Якість відповідей: `core/quality.py`
- YSQ-S3 пайплайн (без текстів YSQ): `validation/ysq_s3.py`

Тести:

```
PYTHONPATH=. python3 -m unittest tests.test_validation -v
```

Покрокова інструкція: [IMPLEMENTATION.md](IMPLEMENTATION.md)
