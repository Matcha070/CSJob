# M2 eval report (รอบกฎอย่างเดียว)

อัปเดต 2026-12-18 · ชุดทดสอบ `eval/gold/` (Claude ร่างป้าย รอ Matcha ตรวจ) · ผลดิบอยู่ใน `eval/results/`

## สรุป

- ขั้นพจนานุกรม (ยังไม่มี LLM) ได้ role accuracy 0.75, level accuracy 0.83, skill precision 0.70, recall 0.92 ยังไม่ถึงด่าน M2 (precision ≥ 0.90, recall ≥ 0.80, role/level ≥ 0.90)
- ถ้านับเฉพาะ 82 ประกาศที่กฎอ่านชื่อตำแหน่งออก role accuracy เป็น 0.915 ส่วนที่เหลือ (18 ประกาศ) กฎส่งต่อให้ LLM ตัดสิน รอบนี้จึงนับเป็นผิด
- รอบ LLM ล่าสุด (Typhoon, prompt v2): role 0.90, level 0.95, skill precision 0.79, recall 0.93 ผ่านด่านทุกข้อยกเว้น skill precision

## ชุดทดสอบ

| | จำนวน |
| --- | --- |
| ประกาศทั้งหมด | 100 (ภาษาอังกฤษ 90, ไทย 10) |
| ไม่ใช่สาย tech (`not_tech`) | 41 |
| สาย tech | 59 ใน 14 อาชีพ (มีอาชีพละ 1–7 ประกาศ; IoT และ BI Developer มีแค่ 1) |
| ระดับ | intern 4, entry 10, mid 12, senior 33 |
| ป้ายที่ไม่แน่ใจ (มี `note`) | 20 |

วิธีเลือก: สุ่มแบบกำหนด seed จากประกาศที่เปิดอยู่และมีเนื้อหา ≥ 300 ตัวอักษร ให้มีทุกอาชีพที่กฎจับได้ ประกาศที่กฎจับไม่ได้ และประกาศภาษาไทยทุกรายการที่มีเนื้อหา

ข้อจำกัด: ภาษาไทยได้แค่ 10% (เป้าเดิม 30%, Matcha ลดเกณฑ์เหลือเท่าที่มีเมื่อ 2026-12-18) เพราะในข้อมูลทั้งหมดมีประกาศภาษาไทย 26 รายการ และไม่มีสาย tech เลย ตัวเลขแยกภาษาไทยจึงใช้ไม่ได้

## ผลแต่ละรอบ (โหมดกฎ)

| รอบ | สิ่งที่แก้ | role acc | level acc | skill P | skill R |
| --- | --- | --- | --- | --- | --- |
| 1 | gold ร่างแรก | 0.65 | 0.76 | 0.555 | 0.937 |
| 2 | ตัด alias ที่กว้างเกินไป (Dashboard, Collaboration, Ownership, Observability, Telecom, LoRa, Algorithms, SOLID ตัวเล็ก) | 0.65 | 0.76 | 0.614 | 0.931 |
| 3 | เพิ่มคำ `not_tech` (ล่าม, FP&A, fraud, โรงแรม, SKU, SMT/process engineer, รปภ.), Product/Project Manager ไม่ใช่ระดับ senior, แก้ป้าย gold 3 ข้อ | 0.75 | 0.83 | 0.653 | 0.931 |
| 4 | อ่านทักษะเฉพาะส่วนคุณสมบัติของประกาศ | 0.75 | 0.83 | 0.70 | 0.922 |

## ผลรอบ LLM (Typhoon `typhoon-v2.5-30b-a3b-instruct`, prompt v1, รันบน GitHub Actions, ค่าใช้จ่าย 0 USD)

| รอบ | role acc | level acc | skill P | skill R | must/nice ตรง |
| --- | --- | --- | --- | --- | --- |
| LLM 1 (นับทักษะใหม่ที่รออนุมัติเป็นผิดด้วย) | 0.90 | 0.88 | 0.67 | 0.93 | 0.96 |
| LLM 2 (นับเฉพาะทักษะในพจนานุกรม, จับชื่อสะกดต่าง เช่น iso27001) | 0.89 | 0.86 | 0.75 | 0.935 | 0.96 |
| LLM 3 (gold นับ soft skill สม่ำเสมอ ตามที่ Matcha เลือก) | 0.89 | 0.88 | 0.78 | 0.93 | 0.96 |
| LLM 4 (ระดับใช้เกณฑ์จำนวนปีก่อนคำตอบ LLM) | 0.89 | **0.95** | 0.78 | 0.94 | 0.96 |
| LLM 5 (prompt v2: งาน ops/finance เป็น not_tech, "Senior Engineer" เปล่าๆ ให้ LLM อ่าน) | **0.90** | **0.95** | 0.79 | **0.93** | 0.96 |

ทดลองเพิ่ม: ถ้าเก็บทักษะจากพจนานุกรมเฉพาะตัวที่ LLM ระบุด้วย precision ขึ้นเป็น 0.83 แต่ recall ลดเหลือ 0.82 จึงยังไม่ใช้

- LLM ช่วยเรื่องอาชีพที่กฎจับไม่ได้ (role 0.75 → 0.89) และแยก must/nice ได้ตรง 96%
- ผลต่างระหว่างสองรอบใน role/level มาจาก LLM ตอบไม่เหมือนเดิมทุกครั้งแม้ temperature 0
- ทักษะใหม่ที่ LLM เจอ 101 รายการเข้า `skill_candidates` รอ Matcha อนุมัติ ไม่นับในคะแนน
- false positive ที่เหลือส่วนใหญ่เป็น soft skill และภาษา (Communication 10, Problem Solving 9, English 9, Self-motivated 7) ซึ่งป้าย gold ร่างไว้ไม่สม่ำเสมอเอง

## ที่ยังผิดบ่อย

- **ทักษะ soft skill** (Communication, English, Leadership, Self-motivated) เป็น false positive ราวครึ่งหนึ่งที่เหลือ บางส่วนเป็นเพราะป้าย gold ไม่สม่ำเสมอ ควรตกลงกติกาว่าจะนับ soft skill เมื่อไหร่
- **Cloud (AWS/Azure/GCP)** ถูกจับเมื่อประกาศพูดถึงแบบผ่านๆ เช่น "cloud platforms (AWS, GCP)"
- **ระดับ** ประกาศที่ไม่บอกจำนวนปีและชื่อไม่มีระดับ (6 ประกาศ) กฎให้ค่าว่าง รอ LLM; ชื่อแบบ "Mid/Senior" กฎเลือก senior
- **อาชีพ** ชื่อที่ทำให้เข้าใจผิด เช่น "AI Solution Engineer" ที่จริงเป็นงานประสานโปรเจกต์, "Senior Engineer, Equipment Cleaning" ที่กฎจัดเป็น software developer

## ขั้นต่อไป

1. Matcha ตรวจ `eval/gold/labels.yaml` (ดูข้อที่มี `note` ก่อน)
2. ใส่ `TYPHOON_API_KEY` แล้วรัน eval แบบ `--llm` เพื่อดูว่า LLM ช่วยเรื่องอาชีพที่กฎจับไม่ได้และ must/nice ได้แค่ไหน
3. ถ้า precision ยังต่ำหลังมี LLM: ให้ LLM ยืนยันทักษะจากพจนานุกรม (ตัดตัวที่ LLM ไม่เห็นว่าเป็นคุณสมบัติ) แล้ววัดใหม่
