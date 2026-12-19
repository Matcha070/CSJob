# Milestones และความคืบหน้า

ทำทีละ milestone ตามลำดับ ต้องผ่านด่านของ milestone ปัจจุบันก่อนถึงจะเริ่มอันถัดไป เสร็จงานไหนให้ติ๊กไว้ แล้วจดสิ่งที่เรียนรู้ในส่วน "บันทึก" ท้ายไฟล์ (การตัดสินใจที่มีผลกับทั้งโปรเจกต์ให้จดใน `docs/decisions.md`)

สถานะปัจจุบัน: **M4a** (เฟส 2 แบบไม่ล็อกอิน) Matcha ให้เริ่มเฟส 2 ก่อนมีข้อมูลครบ 2 ไตรมาส (2026-12-19) dashboard ขึ้นที่ https://fzs8xpj5ob99kfcstwgbhe.streamlit.app และ pipeline รายสัปดาห์บน GitHub Actions รันแล้ว

## M0 ตรวจว่ามีข้อมูลพอไหม

เป้าหมาย: รู้ว่าแบบ 1 ได้ประกาศมากพอจะวิเคราะห์ได้จริงไหม ก่อนลงแรงสร้างส่วนอื่น งานนี้เป็น spike ใช้ script ง่ายๆ ได้ ไม่ต้องลงฐานข้อมูล

- [x] ตั้ง repo: `uv init`, ruff, pytest, `.gitignore` (รวม `.env`) (อยู่ในโฟลเดอร์โปรเจกต์ ยังไม่มี GitHub repo)
- [x] ทำ `config/companies.yaml` รายชื่อบริษัทที่มีสำนักงานในไทยและเปิดรับงาน tech อย่างน้อย 50 บริษัท บริษัทละ 1 แถว ระบุ `name`, `source_system` (greenhouse / lever / unknown), `board_token`, `industry`
- [x] เขียน script ที่ดึงประกาศทั้งหมดของแต่ละบริษัทจาก API แล้วเก็บเป็น JSON ใน `data/m0/` (ไม่ commit)
- [x] กรองเฉพาะประกาศที่อยู่ในไทยหรือ remote ที่รับคนไทย
- [x] จัดอาชีพหยาบๆ จากชื่อตำแหน่ง (keyword ก็พอ) แล้วนับจำนวนต่อกลุ่ม ต่ออาชีพ และต่อระดับ
- [x] นับว่ามีประกาศที่ระบุเงินเดือนกี่ %
- [x] สรุปผลลง `docs/reports/m0-report.md`: จำนวนบริษัทที่ดึงได้จริง, จำนวนประกาศ tech ในไทย, ตัวเลขแยกกลุ่ม/อาชีพ/ระดับ, % ที่มีเงินเดือน, ปัญหาที่เจอ

**ด่าน:** มีประกาศ tech ในไทย ≥ 300 รายการต่อไตรมาส (ประมาณจากที่เปิดอยู่ตอนนี้) ถ้าไม่ถึง ให้หยุดและเสนอทางเลือกให้ Matcha ตัดสิน เช่น ขยายรายชื่อบริษัท เพิ่มระบบรับสมัครงานอื่น หรือไปแบบ 2

## M1 Pipeline เก็บและล้างข้อมูล

- [ ] ตั้ง PostgreSQL (Docker บนเครื่อง + Supabase) และ migration ของตาราง `companies`, `raw_postings`, `postings`, `pipeline_runs` (migration + `docker-compose.yml` เสร็จ ทดสอบกับ Postgres 16 แล้ว เหลือสร้าง Supabase)
- [x] ตัวเชื่อม `greenhouse.py`, `lever.py`, `smartrecruiters.py`, `ashby.py`, `workable.py` และหน้า careers บริษัทไทย (`careers/`) ที่ส่งข้อมูลออกมาในรูปแบบกลางเดียวกัน พร้อมเทสต์จาก JSON ตัวอย่าง
- [x] Collector: ดึงทุกบริษัท, เก็บ raw, อัปเดต `first_seen` / `last_seen` / `is_open`, บริษัทที่ error ไม่ทำให้ทั้งรอบล้ม
- [x] Cleaner: กรองไทย, HTML → ข้อความ, ระบุภาษา, แปลงเงินเดือนเป็นบาทต่อเดือน, รวมประกาศซ้ำ, ตัดข้อมูลติดต่อผู้สรรหาออก
- [x] บันทึก `pipeline_runs` ทุกรอบ
- [x] GitHub Actions รันสัปดาห์ละครั้ง + แจ้งเตือน Discord เมื่อล้ม หรือจำนวนประกาศตกเกิน 50% (`DATABASE_URL` ตั้งแล้ว 2026-12-19; รอบแรกต้องใช้ timeout 180 นาทีเพราะส่งทุกประกาศเข้า LLM)
- [x] เทสต์ว่ารันซ้ำแล้วไม่เกิดประกาศซ้ำ

## M2 ดึงอาชีพ ระดับ และทักษะ

- [x] `config/roles.yaml` ตาม 5 กลุ่มใน PRD หัวข้อ 4 (14 อาชีพ + `not_tech`)
- [x] `config/skills.yaml` รุ่นแรก 150–200 ทักษะ พร้อม alias และหมวด (202 ทักษะ 10 หมวด)
- [x] ติดป้ายชุดทดสอบ 100 ประกาศใน `eval/gold/` (ภาษาไทยอย่างน้อย 30%, กระจายทุกกลุ่ม) (Claude ร่าง, Matcha ตรวจและเห็นด้วยเมื่อ 2026-12-18; ภาษาไทย 10%: Matcha ลดเกณฑ์เหลือเท่าที่มีเมื่อ 2026-12-18 เพราะข้อมูลมีประกาศไทยแค่ 26 รายการและไม่มีสาย tech)
- [x] `eval/run.py` วัด precision / recall ของทักษะ และ accuracy ของอาชีพกับระดับ แยกตามภาษา
- [x] Extractor ขั้นพจนานุกรม (rules)
- [x] Extractor ขั้น LLM: schema, temperature 0, retry 1 ครั้ง, `prompt_version`, ข้ามประกาศที่ `content_hash` ไม่เปลี่ยน (ใช้ Typhoon prompt v2, รัน eval บน GitHub Actions ด้วย secret)
- [x] ตาราง `posting_skills`, `extraction_runs`, `skill_candidates` (`migrations/003_extraction.sql`, ยังไม่ได้ลง Supabase)
- [x] วิธีอนุมัติ `skill_candidates` (`python -m jobmarket.extractor.candidates`)
- [x] รายงานค่าใช้จ่าย LLM ต่อรอบ (`extraction_runs.cost_usd` + `pipeline_runs.llm_cost_usd`; Typhoon ฟรีจึงเป็น 0)

**ด่าน:** precision ≥ 0.90, recall ≥ 0.80, accuracy อาชีพ/ระดับ ≥ 0.90 (ผ่าน 2026-12-19 รอบ LLM 8: 0.917 / 0.936 / 0.95 / 0.949)

## M3 Analytics และ Dashboard

- [x] dbt models: staging → clean → `mart_role_skill_quarter`, `mart_role_salary_quarter`, co-occurrence (+ `mart_role_quarter`, `mart_postings`, `mart_skill_cross_role`, `mart_data_info`, `mart_source_summary`; รันผ่าน `python -m jobmarket.transform`)
- [x] dbt tests: not null / unique / ค่า group อยู่ใน 5 ค่าที่กำหนด (55 รายการ รวมระดับ, สัดส่วน 0–1, ซ่อนเงินเดือน < 10)
- [x] Streamlit 4 หน้า: ภาพรวมตลาด, เจาะอาชีพ, เทียบอาชีพ, เกี่ยวกับข้อมูล
- [x] กฎแสดงผล: เตือนเมื่อ < 20 ประกาศ, ซ่อนเงินเดือนเมื่อ < 10, ลูกศรเมื่อเปลี่ยน > 5 จุด (`dashboard/rules.py` + เทสต์)
- [x] user ฐานข้อมูลแบบอ่านอย่างเดียวสำหรับ dashboard (`migrations/admin/dashboard_reader.sql` รันบน Supabase 2026-12-19, Matcha ตั้งรหัสแล้ว)
- [x] Deploy และใส่ลิงก์ใน README (Streamlit Community Cloud 2026-12-19)
- [x] ปรับหน้าตาเป็นโทนมืดโปร่ง ข้อมูลแต่ละชิ้นอยู่ในการ์ด (`.streamlit/config.toml` + `card()` / CSS ใน `dashboard/common.py`, 2026-12-19)

**ด่านก่อนเริ่มเฟส 2:** มีข้อมูลครบ 2 ไตรมาส (Matcha ให้เริ่มก่อนได้ 2026-12-19; ส่วนที่ต้องใช้ 2 ไตรมาสมีแค่อัตราเติบโต ดู `decisions.md`)

## M4 Skill gap (เฟส 2)

ขอบเขตใน PRD หัวข้อ 10 แบ่งเป็น 2 ส่วน (Matcha เลือก 2026-12-19)

**M4a ไม่ล็อกอิน**
- [x] `dashboard/gap.py`: คะแนนความพร้อม (ทักษะ 20 อันดับแรก, "ต้องมี" นับสูงสุด 2 เท่า), 5 ทักษะที่ควรเรียน (% × (1 + อัตราเติบโต), +25% ต่ออาชีพเป้าหมายที่ใช้ร่วม), เหตุผลเป็นตัวเลข + เทสต์
- [x] หน้า "ทักษะของฉัน": เลือก 1–3 อาชีพ, ติ๊กทักษะแบบค้นหาได้, เก็บตัวเลือกในลิงก์ (`?role=...&skill=...`) ไม่เก็บข้อมูลผู้ใช้
- [ ] Deploy และให้ Matcha ลองใช้
- [ ] ตรวจอัตราเติบโตกับข้อมูลจริงเมื่อมีไตรมาส 2027-Q1

**M4b ระบบสมาชิก (ยังไม่เริ่ม)**
- [ ] Supabase Auth, ตาราง `user_profiles` / `user_skills` พร้อม RLS, user ที่เขียนได้แยกจาก `dashboard_reader`
- [ ] นโยบายความเป็นส่วนตัวตาม PDPA
- [ ] ดูความคืบหน้าข้ามเวลา

## บันทึก

<!-- จดสิ่งที่เจอระหว่างทำ เช่น การตัดสินใจ ปัญหา และตัวเลขสำคัญ เรียงจากใหม่ไปเก่า -->

- 2026-12-19 กวาดรายชื่อ ATS 18,724 บริษัท: เจอ 146 บริษัทที่มีงานในไทย (ใหม่ 115) เพิ่ม 57 บริษัทที่มีงานสาย tech; ประกาศในไทยใหม่ราว 448 รายการ (ชื่อตำแหน่งสาย tech ราว 137) ทดสอบ `--limit 20` ผ่านทั้ง 57 แหล่ง ได้ประกาศในไทย 196 รายการ; ไทยมีงานทำ เข้าจากนอกประเทศไม่ได้

- 2026-12-19 เพิ่มแหล่งงานไทย: connector `jobs2web` กลาง + Central Group (91 ประกาศ, ชื่อสาย tech 5) และ Krungthai Group (14 ประกาศ, สาย tech 3) ทดสอบ `--limit 20` กับ Postgres ในเครื่องผ่าน; ประกาศของ Central Pattana บางส่วนต้นทางมีแต่หัวข้อไม่มีเนื้อหา; Blognone Jobs ตอบ Cloudflare 403 จึงไม่ใช้ (ดู `decisions.md`)

- 2026-12-19 M4a ทดสอบหน้า "ทักษะของฉัน" กับ mart จริงบน Supabase (2026-Q4, intern + entry): Data Analyst 23 ประกาศ, Business Analyst 35 ประกาศ, ส่วน Data Scientist / BI / IoT มีไม่ถึง 20 จึงขึ้นคำเตือน; 5 อันดับที่ควรเรียนติด soft skill (Communication, English, Problem Solving) ก่อนทักษะเทคนิค

- 2026-12-19 Deploy dashboard บน Streamlit Community Cloud; pipeline รอบแรกบน Actions หมดเวลา 60 นาที (Typhoon ราว 6 วินาทีต่อประกาศ, ทำได้ 362 รายการ) ขยายเป็น 180 นาที (PR #3) แล้วรันต่อ

- 2026-12-19 M3 ทดสอบกับข้อมูลจริงในเครื่อง (42 แหล่ง, 1,726 ประกาศเปิดอยู่, extractor แบบกฎเพราะ container เรียก Typhoon ไม่ได้): ได้ประกาศ tech 371 จาก 35 บริษัท, `dbt build` ผ่าน 55/55, dashboard 4 หน้าไม่มี error; ทดลองย้ายครึ่งหนึ่งไปไตรมาสก่อนแล้ว `share_change` และลูกศรคิดถูก; ตอนนี้มีไตรมาสเดียวและเงินเดือน 0 ประกาศ เทรนด์/ลูกศร/เงินเดือนจึงขึ้นว่าข้อมูลยังไม่พอ; Supabase role `jobmarket_pipeline` สร้าง schema ไม่ได้ ต้องให้ admin รัน `migrations/admin/dashboard_reader.sql`

- 2026-12-18 M2 eval รอบ Typhoon (prompt v2): role 0.90, level 0.95, skill P 0.79 / R 0.93, must/nice ตรง 0.96 เหลือ skill precision ที่ยังไม่ถึงด่าน
- 2026-12-19 M2 ผ่านด่าน: eval LLM รอบ 8 (เพิ่มกฎ not_tech ให้ dispute, data privacy, hardware R&D intern ตามที่ Matcha เลือก) role 0.95, level 0.95, skill precision 0.917, recall 0.936
- 2026-12-18 M2 eval LLM รอบ 7 (gold รอบ 2 ที่ Matcha อนุมัติ): role 0.91, level 0.95, skill precision 0.86, recall 0.94 เหลือ precision ที่ยังไม่ถึง 0.90 ดู `reports/m2-eval-report.md`
- 2026-12-18 M2 eval แบบกฎอย่างเดียว (gold ร่าง 100 ประกาศ): role acc 0.75 (0.915 เฉพาะชื่อที่กฎตัดสินได้), level acc 0.83, skill precision 0.70 / recall 0.92 ยังไม่ถึงด่าน รอบ LLM ต้องมี `TYPHOON_API_KEY` ดู `reports/m2-eval-report.md`
- 2026-12-18 พบว่า LINE MAN Wongnai เก็บเนื้อหางานไว้ใน field `content` ไม่ใช่ `description` แก้ connector แล้ว ดึงใหม่ 56 ประกาศ

- 2026-12-18 M1 รันเต็มรอบแรก: 42 แหล่งผ่านหมด, ประกาศในไทยที่เปิดอยู่ 1,726 (ทุกสายงาน, ตัดซ้ำแล้ว), รันซ้ำได้ new 0; เงินเดือนที่อ่านได้ 0; Workable search ตอบ 429 แบบสุ่ม ต้องรอ 30 วิแล้วลองใหม่ต่อหน้า
- 2026-12-18 Matcha ให้ M0 ผ่าน (386 ประกาศ / 36 บริษัท) ทำ `config/companies.yaml` 60 บริษัท และ `m0-report.md` แล้ว เริ่ม M1
- 2026-12-18 รอบหก เพิ่ม Shopee และ PTT Digital: รวม 386 ประกาศ tech ในไทยจาก 36 บริษัท (206 มีวันที่ภายใน 90 วัน); SCB TechX/Krungsri/AIS/Bitkub ไม่มีหน้า careers ของตัวเอง
- 2026-12-18 รอบห้า เพิ่มหน้า careers ของ LINE MAN Wongnai และ Kasikorn/KBTG: รวม 335 ประกาศ tech ในไทยจาก 34 บริษัท; Workday ถูกบล็อก, True/ttb spark ติด robots.txt
- 2026-12-18 รอบสาม ขยายรายชื่อบริษัท: ประกาศ tech ในไทย 296 จาก 32 บริษัท (ตัดซ้ำแล้ว), ลงภายใน 90 วัน 206 แต่ราวครึ่งของส่วนเพิ่มมาจาก Bjak/DoIt ที่ลง remote หลายประเทศ, Facebook ใช้ไม่ได้ตาม terms
- 2026-12-18 รอบสอง รวม 5 ระบบ (เพิ่ม SmartRecruiters, Workable search, Ashby): ประกาศ tech ในไทยเปิดอยู่ 203 จาก 29 บริษัท, ลงภายใน 90 วัน 112, ยังต่ำกว่าด่าน 300/ไตรมาส ดู `reports/m0-first-pull.md`
- 2026-12-18 ดึงจริงรอบแรก (เดา token 118 ชื่อ): ประกาศ tech ในไทย 91 รายการ, 82 มาจาก Agoda, มีเงินเดือน 0% ดู `reports/m0-first-pull.md`
