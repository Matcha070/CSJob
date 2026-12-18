# M0 report: มีข้อมูลพอไหม

สรุปผล spike M0 (2026-12-18) รายละเอียดการดึงแต่ละรอบอยู่ใน [m0-first-pull.md](m0-first-pull.md) ข้อมูลดิบและ script อยู่ใน `data/m0/` (ไม่ commit) ดูตัวเลขแบบกราฟได้ที่ [dashboard M0](https://claude.ai/artifact/3P5qrVRTbRjC5DoxZ4cE3d)

## ผลตามด่าน

| ตัวชี้วัด | ค่า |
| --- | --- |
| ประกาศ tech ในไทยที่เปิดอยู่ (ตัดซ้ำในบริษัทเดียวกันแล้ว) | **386** |
| บริษัทที่มีประกาศ tech ในไทย | 36 (รายชื่อบริษัทที่มีงานในไทยทั้งหมด 60 ใน `config/companies.yaml`) |
| ประกาศที่มีวันที่และลงภายใน 90 วัน | 206 (แหล่งหน้า careers บริษัทไทยไม่มีวันที่) |
| ถ้าไม่นับ Bjak / DoIt (ลงประกาศ remote ซ้ำหลายประเทศ) | 293 |
| ประกาศที่ระบุเงินเดือน | 0 (0%) |

**ด่าน M0 (≥ 300 ต่อไตรมาส ประมาณจากที่เปิดอยู่):** ผ่านแบบเฉียดๆ Matcha ตัดสินให้ผ่านและไปต่อ M1 เมื่อ 2026-12-18 (ดู `docs/decisions.md`) ตัวเลขรายไตรมาสจริงจะได้จาก `first_seen` หลัง pipeline รายสัปดาห์รันไปสักพัก

## แหล่งข้อมูล (ประกาศ tech ในไทย)

| แหล่ง | วิธี | ประกาศ |
| --- | --- | --- |
| Workable | หน้าค้นหารวม `jobs.workable.com` location=Thailand | 103 |
| Ashby | Posting API รายบริษัท | 94 (Bjak/DoIt 93) |
| หน้า careers บริษัทไทย | LINE MAN Wongnai, Kasikorn/KBTG, Shopee, PTT Digital | 90 |
| Greenhouse | Job Board API รายบริษัท | 77 (Agoda 67) |
| SmartRecruiters | Posting API กรอง country=th | 20 |
| Lever | Postings API รายบริษัท | 2 |

## แยกกลุ่ม ระดับ และอาชีพ (keyword จากชื่อตำแหน่ง)

| กลุ่ม | ประกาศ |
| --- | --- |
| Data & AI | 146 |
| Software Development | 130 |
| อื่นๆ ใน tech | 73 |
| Network & Security | 35 |
| IoT | 2 (ต่ำกว่า 20 ต้องขึ้นคำเตือน) |

| ระดับ | ประกาศ |
| --- | --- |
| senior ขึ้นไป | 217 |
| mid / ไม่ระบุ | 122 |
| intern | 24 |
| entry | 23 |

อาชีพที่เจอมากสุด (หยาบมาก จะทำให้ละเอียดใน M2): ML / AI Engineer 95 (ในนี้ 69 มาจาก Bjak/DoIt), Data Analyst / BI 44, Software Engineer ทั่วไป 40, Backend 36, DevOps / SRE / Cloud 22, Business / System Analyst 19, Security 15, SAP / ERP 14, Product / Project Manager 13, IT Support 13, QA 12, Mobile 11, Data Engineer 10, Data Scientist 8, Full stack 6, Network 4, Frontend 2

## ปัญหาที่เจอ

- **ไม่มีเงินเดือนเลย** หน้าเงินเดือนใน PRD จะไม่มีข้อมูลจากแหล่งเหล่านี้ ต้องตัดสินใจใน M3/M4 ว่าจะซ่อนหรือหาแหล่งอื่น
- **งานระดับ entry/intern น้อย** (47 จาก 386) ทั้งที่ dashboard ตั้งค่าเริ่มต้นเป็น intern + entry ส่วนใหญ่มาจาก Shopee
- **กระจุกตัว** Agoda + Bjak/DoIt + CP Axtra + Shopee = 249 จาก 386
- **Bjak/DoIt** ลงประกาศตำแหน่งเดียวกันเป็น remote หลายประเทศ ทำให้ AI Engineer สูงเกินจริง ควรมีตัวกรองหรือธงใน cleaner
- **บริษัทไทยรายใหญ่ส่วนมากไม่อยู่บน ATS ที่มี API** (SCB, SCB TechX, Krungsri, AIS, Bitkub, Ascend) ลงแค่ JobsDB/JobThai/LinkedIn ซึ่งดึงไม่ได้ Workday (SCB ฯลฯ) บล็อกการเรียกอัตโนมัติ True และ ttb spark ติด robots.txt
- **หน้า careers แต่ละบริษัทต้องเขียน connector แยก** และไม่มีวันที่ลงประกาศ ต้องใช้ `first_seen` แทน
- **keyword ผิดบริบท** เช่น Data Center, Pullman (llm), SOC ของ Shopee SPX = ศูนย์คัดแยกพัสดุ แก้ด้วยรายการคำยกเว้นแล้ว แต่ M2 ควรมีชุด gold ตรวจ
- Workable รายบริษัทตอบ 429 ตลอด ใช้หน้าค้นหารวมแทน
