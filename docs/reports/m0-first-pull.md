# M0 ดึงข้อมูลจริงรอบแรก (2026-12-18)

รอบทดลองก่อนทำ `config/companies.yaml` ตัวจริง ยังไม่ใช่ `m0-report.md`

## ทำอะไร
- เรียก Greenhouse Job Board API (`/v1/boards/{token}/jobs?content=true`) และ Lever Postings API (`/v0/postings/{token}?mode=json`) พร้อม User-Agent ของโปรเจกต์ เว้น 0.5 วินาทีต่อ request
- ลอง board token ที่เดาจากชื่อบริษัท 118 ชื่อ เจอบอร์ดจริง 27 บริษัท (บางอันอาจเป็นบริษัทชื่อซ้ำ เช่น `robinhood`, `flash`, `fleet`)
- กรองไทยจาก location ที่มีคำว่า Thailand / Bangkok / Chiang Mai / Phuket
- จัดกลุ่มอาชีพและระดับจากชื่อตำแหน่งด้วย keyword แบบหยาบ

## ผล
| ตัวชี้วัด | ค่า |
| --- | --- |
| ประกาศทั้งหมดที่ดึงได้ (ทุกประเทศ) | ~5,400 |
| ประกาศที่อยู่ในไทย | 246 (Agoda 214) |
| ประกาศ tech ในไทย (keyword) | 91 (Agoda 82, Sertis 6, Binance/Datadog/Xendit อย่างละ 1) |
| แยกกลุ่ม | Data & AI 58, Software Dev 25, Network & Security 8, IoT 0 |
| แยกระดับ | senior+ 47, mid/ไม่ระบุ 21, intern 15, entry 8 |
| มีเงินเดือนในประกาศ | 0 / 91 |
| remote/APAC ที่ไม่ได้ระบุไทย | 1,063 (ยังไม่นับ ต้องตัดสินว่า "remote ที่รับคนไทย" นับแค่ไหน) |

## ข้อสังเกต
- ยังห่างด่าน 300 ประกาศ tech ต่อไตรมาสมาก และข้อมูลพึ่ง Agoda บริษัทเดียวเกือบ 90%
- บริษัทไทยที่ลอง (LINE MAN Wongnai, KBTG, SCB, Bitkub, Opn ฯลฯ) ไม่เจอบน Greenhouse/Lever ด้วย token ที่เดา อาจใช้ระบบอื่นหรือ token ไม่ตรง
- keyword หยาบเกินไป: "Marketing Analyst", "Commercial Analyst" ถูกนับเป็น Data & AI
- ไม่มีเงินเดือนเลย คอลัมน์เงินเดือนจะเป็น `NULL` เกือบทั้งหมด

## ไฟล์
- ข้อมูลดิบ: `data/m0/raw/` (gh_* = Greenhouse, lv_* = Lever)
- script: `data/m0/scripts/` (`probe.py`, `th.py`, `summ.py`)

---

# รอบสอง: รวมหลายแหล่ง (2026-12-18)

Matcha ขอให้รวบรวมจากหลายแหล่ง จึงเพิ่ม SmartRecruiters, Workable และ Ashby (API สาธารณะ) และหาบริษัทจากการค้นเว็บหาหน้า careers ที่พูดถึงกรุงเทพฯ

| แหล่ง | วิธีดึง | ประกาศทั้งหมด | อยู่ในไทย | tech ในไทย |
| --- | --- | ---: | ---: | ---: |
| Greenhouse | Job Board API รายบริษัท (12 บอร์ด) | 3,249 | 281 | 77 |
| Workable | หน้าค้นหารวม jobs.workable.com, location=Thailand | 511 | 511 | 104 |
| SmartRecruiters | Posting API รายบริษัท, country=th | 330 | 330 | 20 |
| Lever | Postings API รายบริษัท | 266 | 14 | 2 |
| Ashby | Posting API รายบริษัท | 444 | 17 | 0 |
| **รวม** | | 4,800 | 1,153 | **203** |

- บริษัทที่มีประกาศ tech ในไทย 29 บริษัท: Agoda 67, CP Axtra 45, Ajaib 26, Bosch 9, 2C2P 6, Sertis 5 ...
- กลุ่ม: Software Dev 79, Data & AI 68, Network & Security 28, อื่นๆ ใน tech 26, IoT 2
- ระดับ: senior+ 130, mid/ไม่ระบุ 53, intern 18, entry 2
- ลงประกาศภายใน 90 วันและยังเปิดอยู่ 112 รายการ (ภายใน 30 วัน 46) ประมาณได้ราว 150–250 ต่อไตรมาส ยังต่ำกว่าด่าน 300
- เงินเดือนระบุ 0 รายการ
- Workable รายบริษัท (`apply.workable.com`) โดน 429 ตลอด จึงใช้หน้าค้นหารวมแทน ซึ่งดีกว่าเพราะครอบคลุมทุกบริษัทที่ใช้ Workable
- keyword ปรับแล้วให้ตัด "Data Center", "AI Evaluator", งานก่อสร้าง/โรงแรมออก แต่ยังต้องให้ LLM ช่วยใน M2

Dashboard: https://claude.ai/artifact/3P5qrVRTbRjC5DoxZ4cE3d
ข้อมูล: `data/m0/raw_multi/`, `data/m0/analysis_multi.json`, script `data/m0/scripts/collect.py`, `workable_search.py`, `analyze.py`

---

# รอบสาม: ขยายรายชื่อบริษัท + ตรวจแหล่งอื่น (2026-12-18)

- ลองชื่อบริษัทที่มีสำนักงานในไทยเพิ่มอีกราว 150 ชื่อ (รวมรูปแบบชื่อบอร์ด) บน Greenhouse / Lever / Ashby และค้นเว็บหาบอร์ดที่พูดถึง Bangkok
- เจอบอร์ดใหม่ที่มีประกาศในไทย: Bjak และ DoIt (Ashby, กลุ่มเดียวกัน), Thoughtworks (Ashby), Crypto.com (Lever), Payoneer, Bybit, Thunes (Greenhouse)
- บริษัทไทยรายใหญ่ (LINE MAN Wongnai, KBTG, SCB TechX, Krungsri, True, AIS, Bitkub, Opn, Central Tech ฯลฯ) ยังไม่เจอบนระบบที่มี API สาธารณะเลย น่าจะใช้ Workday, SuccessFactors หรือหน้า careers ของตัวเอง
- ตัดประกาศซ้ำ (บริษัทเดียวกัน ชื่อตำแหน่งเดียวกัน) ตาม FR-2.4
- จัดกลุ่มจากชื่อตำแหน่งส่วนหน้า " - " ก่อน เพื่อไม่ให้ชื่อผลิตภัณฑ์ เช่น "AI Finance Agent" ทำให้ Backend Engineer ไปอยู่ Data & AI

| ตัวชี้วัด | ค่า |
| --- | ---: |
| ประกาศ tech ในไทยที่เปิดอยู่ (ตัดซ้ำ) | 296 |
| บริษัท | 32 |
| ลงภายใน 90 วัน | 206 |
| ลงภายใน 90 วัน ไม่นับ Bjak/DoIt | ~113 |
| intern + entry | 20 |

แยกแหล่ง: Workable 103, Ashby 94, Greenhouse 77, SmartRecruiters 20, Lever 2
แยกกลุ่ม: Software Dev 119, Data & AI 93, อื่นๆ ใน tech 54, Network & Security 28, IoT 2

**ข้อควรระวัง:** Bjak + DoIt มี 93 รายการ (ราว 1 ใน 3) เป็นตำแหน่ง remote ชื่อเดียวกันที่ลงในหลายประเทศ อาจไม่ใช่การจ้างในไทยจริง

## แหล่งอื่นที่ตรวจแล้ว
| แหล่ง | ผล |
| --- | --- |
| Facebook (กลุ่ม/เพจหางาน) | ใช้ไม่ได้ Meta ห้ามเก็บข้อมูลอัตโนมัติโดยไม่ได้รับอนุญาต และปิด Groups API ไปแล้ว ขัดกฎใน CLAUDE.md |
| กระทรวงแรงงาน (LMIS API) / data.go.th | มี API แต่เป็นสถิติรวม (จำนวนตำแหน่งว่างตามจังหวัด/เพศ) ไม่มีตัวประกาศ ใช้ดึงทักษะไม่ได้ แต่ใช้เป็นตัวเลขอ้างอิงภาพรวมได้ ต้องลงทะเบียนขอ API key |
| ไทยมีงานทำ (กรมการจัดหางาน) | เว็บค้นหางาน ไม่พบ API สาธารณะ ยังไม่ได้ดึง |
| Workday / SuccessFactors (บริษัทใหญ่และธนาคาร) | หน้า careers โหลดข้อมูลเป็น JSON ได้ แต่ไม่ใช่ API ที่เปิดให้ใช้อย่างเป็นทางการ ต้องให้ Matcha ตัดสินก่อน |
| JobsDB, JobThai, LinkedIn | ห้ามตามกฎ |

---

# รอบสี่: ทดลอง Workday (2026-12-18)

- หน้า careers บน Workday ที่มีงานในไทย: SCB (peopleplus), Accenture, AIA, FWD, UOB, Hitachi, Minor, Cisco, P&G, IQVIA
- robots.txt อนุญาต แต่หลังเรียกไม่กี่ครั้ง Workday ตอบ 429 พร้อมหน้า bot challenge จึงหยุดทันที
- ก่อนโดนบล็อกได้ประกาศในไทย 185 รายการจาก 7 บริษัท เป็นงาน tech แค่ราว 15 (Hitachi 7, AIA 2, P&G 2, IQVIA 2, Cisco 1, Minor 1) ข้อมูล SCB โหลดได้รอบแรก (40 ประกาศ) แต่ไฟล์ถูกเขียนทับตอนโดนบล็อก
- สรุป: ไม่เหมาะกับ pipeline รายสัปดาห์ และไม่ได้รวมเข้า dashboard ข้อมูลบางส่วนเก็บไว้ที่ `data/m0/raw_workday_partial/`

---

# รอบห้า: หน้า careers บริษัทไทยโดยตรง (2026-12-18)

| บริษัท | ระบบ | robots.txt | ผล |
| --- | --- | --- | --- |
| LINE MAN Wongnai | JSON ที่หน้า careers ใช้ (`careers-api.lmwn.com/api/position/`) | อนุญาตทั้งหมด | 56 ตำแหน่ง, tech 16 |
| Kasikorn / KBTG | SuccessFactors (jobs2web) หน้า `/search/` | อนุญาตหน้าค้นหา | 43 ตำแหน่ง, tech 23 |
| True | SuccessFactors แบบใหม่ โหลดผ่าน `/services/` | ห้าม `/services/` | ไม่ได้ดึง |
| ttb spark | โหลดผ่าน `/api/*` | ห้าม `/api/*` | ไม่ได้ดึง |

- ประกาศจากสองบริษัทนี้ไม่มีวันที่ลงประกาศ จึงไม่ถูกนับใน "ลงภายใน 90 วัน"
- รวมทั้งหมดตอนนี้: ประกาศ tech ในไทยที่เปิดอยู่ 335 รายการ จาก 34 บริษัท (ตัดซ้ำแล้ว)
- connector แบบนี้ต้องเขียนแยกรายบริษัท และพังได้ถ้าบริษัทเปลี่ยนเว็บ

---

# รอบหก: เพิ่มหน้า careers บริษัทอื่น (2026-12-18)

| บริษัท | ระบบ | robots.txt | ผล |
| --- | --- | --- | --- |
| Shopee (Sea) | JSON ที่หน้า careers.shopee.co.th ใช้ (`ats.workatsea.com/ats/api/v1/user/job/list/?city_ids=31`) | ไม่มี robots.txt | 383 ตำแหน่งในกรุงเทพฯ, tech 44 (ตัดซ้ำแล้ว) |
| PTT Digital | `careers.pttdigital.com/api/Search_position.aspx` (POST ที่หน้าเว็บใช้) | ไม่มี robots.txt | 8 ตำแหน่ง, tech 7 (ส่วนใหญ่ SAP/BA) |
| SCB TechX, Krungsri, AIS, Bitkub, Ascend | ไม่เจอหน้า careers ของตัวเอง ลงแค่ JobsDB/JobThai/LinkedIn (หรือ Workday ของ SCB ที่บล็อก) | - | ไม่ได้ดึง |

- งาน Shopee ส่วนใหญ่เป็นโลจิสติกส์ (SPX) คำว่า SOC = sorting centre และ "network" = เครือข่ายขนส่ง จึงเพิ่มกฎตัดออก ไม่ให้นับเป็น Network & Security
- Shopee ให้ระดับงานมาเป็น field (Internship / Entry / Experienced / Team Lead) ใช้แทนเมื่อชื่อตำแหน่งไม่บอกระดับ
- รวมทั้งหมดตอนนี้: ประกาศ tech ในไทยที่เปิดอยู่ 386 รายการ จาก 36 บริษัท (ตัดซ้ำแล้ว) ลงภายใน 90 วันที่มีวันที่ 206 (แหล่ง careers บริษัทไทยไม่มีวันที่)
- เจอ Blognone Jobs (jobs.blognone.com) เป็นบอร์ดงานสาย tech ของไทย ยังไม่ได้แตะ เพราะเป็นบอร์ดรวม ต้องให้ Matcha อนุมัติและเช็กข้อตกลงก่อน
