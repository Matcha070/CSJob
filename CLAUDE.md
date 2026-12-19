# CLAUDE.md

ไฟล์นี้บอก Claude ว่าโปรเจคนี้คืออะไร ใช้อะไรสร้าง และต้องทำงานแบบไหน อ่านไฟล์นี้ก่อนเริ่มงานทุกครั้ง

## โปรเจคนี้คืออะไร

ระบบวิเคราะห์ตลาดงานสาย tech ในไทย สำหรับนักศึกษา CS ระบบเก็บประกาศงานจาก API สาธารณะของระบบรับสมัครงาน (Greenhouse, Lever) แล้วใช้พจนานุกรมร่วมกับ LLM ดึงอาชีพ ระดับตำแหน่ง และทักษะออกมา จากนั้นแสดงผลบน dashboard เพื่อตอบคำถามว่า "ควรเรียนอะไร ตลาดต้องการทักษะหรืออาชีพแบบไหน"

- รายละเอียดทั้งหมดอยู่ใน `docs/PRD.md` ถ้ามีอะไรขัดกัน ให้ยึด PRD
- ความคืบหน้าและงานถัดไปอยู่ใน `docs/milestones.md`
- การตัดสินใจสำคัญอยู่ใน `docs/decisions.md` สารบัญเอกสารทั้งหมดอยู่ใน `docs/README.md`
- เจ้าของโปรเจคคือ Matcha นักศึกษา CS ที่ทำโปรเจคนี้ไว้ใส่ resume สำหรับสมัครงานสาย data, AI และ BA

## สถานะ

ดูสถานะล่าสุดที่ `docs/milestones.md` (ที่เดียวที่บอกสถานะจริง)

## Stack

| ส่วน | เครื่องมือ |
| --- | --- |
| ภาษา | Python 3.12, จัดการ dependency ด้วย `uv` |
| ฐานข้อมูล | PostgreSQL (Supabase); ตอนพัฒนาบนเครื่องใช้ Postgres ใน Docker |
| แปลงข้อมูล | dbt (dbt-postgres) |
| LLM | Typhoon (`typhoon-v2.5-30b-a3b-instruct`) ผ่าน API ฟรีของ opentyphoon.ai, key อยู่ใน `TYPHOON_API_KEY` |
| Dashboard | Streamlit |
| ตั้งเวลารัน | GitHub Actions (cron สัปดาห์ละครั้ง) |
| Lint / test | ruff, pytest |

ห้ามเพิ่ม dependency ใหม่ หรือเปลี่ยนเครื่องมือในตารางนี้ โดยไม่ถาม Matcha ก่อน

## โครงสร้าง repo (เป้าหมาย)

```
config/
  companies.yaml      # รายชื่อบริษัท + ระบบรับสมัครงาน + board token
  roles.yaml          # กลุ่มอาชีพ / อาชีพ / คำในชื่อตำแหน่ง
  skills.yaml         # พจนานุกรมทักษะ: ชื่อหลัก, alias, หมวด
src/jobmarket/
  connectors/         # หนึ่งไฟล์ต่อหนึ่งแหล่งข้อมูล (greenhouse.py, lever.py)
  cleaner.py
  extractor/          # rules.py (พจนานุกรม), llm.py, schema.py
  pipeline.py         # เรียกทุกขั้นตามลำดับ
dbt/                  # models: staging -> clean -> mart
dashboard/app.py      # Streamlit
eval/gold/            # ชุดทดสอบที่ติดป้ายเอง (100 ประกาศ)
tests/
docs/
  README.md           # สารบัญเอกสาร
  PRD.md              # สเปกหลัก (ยึดไฟล์นี้เมื่อขัดกัน)
  milestones.md       # checklist และสถานะ
  decisions.md        # บันทึกการตัดสินใจ
  reports/            # รายงานผล เช่น m0-report.md
```

## คำสั่ง

setup แล้วถึง M1 (2026-12-18) ต้องมี Postgres และ `DATABASE_URL` ใน `.env` (ดู `.env.example`) เทสต์ที่ใช้ฐานข้อมูลจะรันเมื่อตั้ง `TEST_DATABASE_URL` (ฐานนั้นจะถูกล้าง) dashboard อ่าน `DASHBOARD_DATABASE_URL` (user `dashboard_reader`) ถ้าไม่ตั้งจะใช้ `DATABASE_URL`:

- `uv sync`: ติดตั้ง dependency
- `uv run pytest`: รันเทสต์
- `uv run ruff check . && uv run ruff format .`: ตรวจและจัดรูปแบบโค้ด
- `uv run python -m jobmarket.pipeline --limit 20`: รัน pipeline กับข้อมูลชุดเล็ก
- `uv run python -m jobmarket.extractor [--limit 20] [--no-llm]`: ดึงอาชีพ ระดับ ทักษะ เฉพาะประกาศใหม่หรือเปลี่ยน (pipeline เรียกให้อัตโนมัติ)
- `uv run python -m jobmarket.extractor.candidates`: ตรวจและอนุมัติทักษะใหม่ใน `skill_candidates`
- `uv run python -m eval.run [--llm]`: วัดความแม่นยำกับชุดทดสอบ
- `uv run python -m jobmarket.transform build`: สร้างตาราง mart ด้วย dbt (อ่าน `DATABASE_URL` ให้เอง; หรือ `cd dbt && dbt build` ถ้าตั้ง `DBT_HOST` ฯลฯ ไว้)
- `uv run streamlit run dashboard/app.py`: เปิด dashboard

## กฎที่ห้ามละเมิด

**แหล่งข้อมูล**
- ใช้ได้เฉพาะ API สาธารณะที่เปิดให้ดึงประกาศงาน (Greenhouse Job Board API, Lever Postings API) หรือแหล่งที่ Matcha อนุมัติใน `docs/PRD.md`
- ห้าม scrape JobsDB, JobThai, LinkedIn หรือเว็บไหนก็ตามที่ข้อตกลงการใช้งานห้ามเก็บข้อมูล ถึงจะมีคนขอก็ห้าม
- เคารพ rate limit, ใส่ User-Agent ของโปรเจค และเว้นระยะระหว่าง request

**ข้อมูล**
- ห้ามเก็บชื่อ อีเมล หรือเบอร์โทรของผู้สรรหาที่อยู่ในประกาศไว้ในชั้น clean และต้องตัดออกก่อนส่งเข้า LLM
- ประกาศที่ไม่ระบุเงินเดือนให้เก็บเป็น `NULL` ห้ามเดาหรือเติมค่าเอง
- ทุกตัวเลขบน dashboard ต้องแสดงจำนวนประกาศและช่วงเวลาที่ใช้คำนวณ
- กลุ่มที่มีประกาศน้อยกว่า 20 รายการให้แสดงคำเตือน ส่วนเงินเดือนที่มีประกาศน้อยกว่า 10 รายการห้ามแสดงตัวเลข

**LLM**
- ใช้ temperature 0 และให้ตอบเป็น JSON ที่ตรวจด้วย schema (`extractor/schema.py`) ถ้าไม่ผ่านให้ลองใหม่ 1 ครั้ง แล้วส่งเข้าคิวตรวจ
- บันทึก `model` และ `prompt_version` ไว้กับทุกผลลัพธ์ ถ้าแก้ prompt ต้องเพิ่มเลขเวอร์ชัน
- ประกาศที่เนื้อหาไม่เปลี่ยนห้ามส่งเข้า LLM ซ้ำ ให้ใช้ hash ของเนื้อหาเช็ก
- ค่า LLM รวมต้องไม่เกิน 5 USD ต่อเดือน ถ้างานไหนจะทำให้เกินต้องถามก่อน
- ทักษะใหม่ที่ LLM เจอจะเข้า `skill_candidates` ก่อน ห้ามเพิ่มลง `skills.yaml` เองโดยไม่ผ่านการอนุมัติ

**ความลับ**
- API key อยู่ใน `.env` (ห้าม commit) และ GitHub Secrets เท่านั้น
- dashboard เชื่อมต่อฐานข้อมูลด้วย user ที่อ่านได้อย่างเดียว

## วิธีทำงานกับ Matcha

- ตอบและอธิบายเป็นภาษาไทย ส่วนศัพท์เทคนิค ชื่อไฟล์ และโค้ดใช้ภาษาอังกฤษตามปกติ
- ทำทีละ milestone ตามลำดับใน `docs/milestones.md` ก่อนเริ่มงานใหญ่ให้เสนอแผนสั้นๆ แล้วรอ Matcha ตอบตกลง
- อธิบายแนวคิดสั้นๆ ว่าทำไมถึงออกแบบแบบนี้ ก่อนลงมือเขียนโค้ด
- ตอนแก้โค้ดที่มีอยู่แล้ว ให้แก้เฉพาะจุดที่จำเป็น (minimal diff) ห้ามเขียนใหม่ทั้งไฟล์
- ทดสอบกับข้อมูลชุดเล็กก่อน (`--limit 20`) แล้วค่อยรันทั้งชุด
- ถ้าแก้ prompt หรือพจนานุกรม ต้องรัน eval แล้วรายงานค่า precision / recall เทียบกับรอบก่อน
- เสร็จงานแต่ละชิ้นแล้วให้อัปเดต checklist ใน `docs/milestones.md` ถ้ามีการตัดสินใจที่เปลี่ยนแนวทาง ให้เพิ่มลง `docs/decisions.md`

## นิยามที่ใช้ทั้งโปรเจค

- **ระดับตำแหน่ง:** `intern`, `entry` (junior / new grad / ประสบการณ์ 0–2 ปี), `mid`, `senior`; dashboard ใช้ค่าเริ่มต้นเป็น intern + entry
- **กลุ่มอาชีพ:** Data & AI, Network & Security, Software Development, IoT, อื่นๆ (รายการอาชีพเต็มอยู่ใน `docs/PRD.md`)
- **ไตรมาสของประกาศ:** นับจาก `first_seen` ประกาศที่เปิดค้างข้ามไตรมาสไม่นับซ้ำ
- **ประกาศปิด:** ประกาศที่ไม่พบในการดึงรอบล่าสุด

## งานจะถือว่าเสร็จเมื่อ

- เทสต์ผ่าน และ ruff ไม่มี error
- โค้ดที่เพิ่มมีเทสต์ครอบคลุม โดยเฉพาะ connector, cleaner และ parser
- ถ้าแตะส่วน extractor ต้องรัน eval แล้วค่าไม่ต่ำกว่าเกณฑ์ (precision ≥ 0.90, recall ≥ 0.80)
- อัปเดต `docs/milestones.md` แล้ว
