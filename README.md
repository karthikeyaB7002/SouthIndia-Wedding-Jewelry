# Sri Anandha Jewelers — Virtual South Indian Wedding Jewelry Exhibition

A full-stack **Python Flask** and **AWS (DynamoDB, SNS, IAM, EC2)** web application showcasing traditional South Indian bridal jewelry, complete with a **Wishlist -> Cart -> Checkout** flow, a **Heritage Jewelry Quiz** awarding a **10% discount coupon**, and a **User Dashboard**.

## Quick Start

1. Read the complete setup, DynamoDB table creation, IAM Role, SNS, and EC2 deployment instructions in [`DOCUMENTATION.md`](DOCUMENTATION.md).
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Run connected to Amazon DynamoDB & Amazon SNS (with IAM Role or AWS credentials):
   ```bash
   python app.py
   ```
4. Or preview locally in memory before creating AWS tables:
   ```powershell
   $env:LOCAL_DEMO_MODE = "true"
   python app.py
   ```

## Folder Structure
- `app.py` — Complete Python Flask backend & Boto3 AWS integration
- `templates/` — All HTML templates with embedded CSS and JavaScript (no `static/` folder)
- `requirements.txt` — Python dependencies
- `DOCUMENTATION.md` — Full project & AWS deployment guide

