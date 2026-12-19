# CSJob: ระบบวิเคราะห์ตลาดงานสาย CS ในไทย

เก็บประกาศงานสาย tech ในไทยจาก API สาธารณะ (Greenhouse, Lever) ดึงอาชีพ ระดับ และทักษะด้วยพจนานุกรมร่วมกับ LLM แล้วแสดงบน dashboard เพื่อบอกนักศึกษา CS ว่าตลาดต้องการทักษะอะไร

**สถานะ:** ดู [docs/milestones.md](docs/milestones.md)

**Dashboard:** https://fzs8xpj5ob99kfcstwgbhe.streamlit.app (รันในเครื่อง: `uv run streamlit run dashboard/app.py`)

## เอกสาร

| ไฟล์ | ใช้ทำอะไร |
| --- | --- |
| [CLAUDE.md](CLAUDE.md) | กฎและวิธีทำงานสำหรับ Claude |
| [docs/README.md](docs/README.md) | สารบัญเอกสารทั้งหมด |
| [docs/PRD.md](docs/PRD.md) | สเปกหลักของระบบ |
| [docs/milestones.md](docs/milestones.md) | checklist และความคืบหน้า |

Stack: Python 3.12 (uv), PostgreSQL (Supabase), dbt, Streamlit, GitHub Actions
