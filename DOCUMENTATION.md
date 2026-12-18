# Sri Anandha Jewelers — Project Documentation

## 1. Project Overview

**Sri Anandha Jewelers** is a cloud-hosted **Virtual South Indian Wedding Jewelry Exhibition and Online Store** built with **Python Flask**, **Boto3**, **Amazon DynamoDB**, **Amazon SNS**, **AWS IAM**, and **Amazon EC2**.

### Key Capabilities
- **Patron Registration & Login:** Secure password hashing via Werkzeug (`generate_password_hash` / `check_password_hash`) and persistent user profiles in Amazon DynamoDB.
- **Virtual Jewelry Exhibition:** Curated gallery of 12 traditional 22K South Indian bridal ornaments (Lakshmi Kasu Mala, Chettinad Manga Mala, Guttapusalu Pearl Haram, Attigai Emerald Choker, Mahalakshmi Oddiyanam, Mayil Vanki, Netti Chutti, etc.) with category filtering, keyword search, sorting, and heritage story inspection.
- **Wishlist & Move-to-Cart Workflow:** Patrons can bookmark pieces to their Wishlist (`SriAnandha_Wishlist`) and move any saved piece directly into their Shopping Cart (`SriAnandha_Cart`).
- **Shopping Cart & Checkout:** Quantity updates, subtotal calculation, 10% quiz coupon redemption, insured delivery details capture, and order persistence (`SriAnandha_Orders`).
- **South Indian Traditional Jewelry Quiz (10% Discount Reward):** A 32-question cultural knowledge bank (`INITIAL_QUIZ_QUESTIONS` / `SriAnandha_QuizQuestions`). Each attempt randomly selects **10 unique questions** using `random.SystemRandom`, randomizes option order, displays one question at a time with Previous/Next navigation, scores strictly on the server, and awards a unique **10% OFF coupon** (30-day expiry) when scoring **8/10 (80%) or higher**.
- **User Dashboard & My Coupons:** Displays patron details, earned coupons (`ACTIVE`, `REDEEMED`, `EXPIRED`) with expiry dates and one-click copy, quiz attempt history, saved wishlist items, cart count, and full order history.
- **AWS Cloud Integration:**
  - **Amazon DynamoDB:** Stores users, jewelry catalog, wishlist, cart, orders, and quiz attempts.
  - **Amazon SNS:** Publishes real-time alerts on new patron registration, quiz coupon issuance, and order confirmation.
  - **AWS IAM Role:** Attached to the Amazon EC2 instance so `boto3` authenticates securely without any hardcoded AWS keys.
  - **Amazon EC2:** Hosts the Flask application using Gunicorn.

---

## 2. Folder Structure

```text
southINDIA/
├── app.py                   # Complete Python Flask backend & Boto3 AWS integration
├── requirements.txt         # Python dependencies (Flask, Boto3, Werkzeug, Gunicorn)
├── README.md                # Quick-start overview
├── DOCUMENTATION.md         # Complete architecture, DynamoDB, IAM, SNS & EC2 guide
└── templates/               # All HTML, embedded CSS, and embedded JS (no static/ folder)
    ├── _artwork.html        # Reusable inline SVG artwork for all 12 bridal pieces
    ├── base.html            # Responsive layout, navigation, theme CSS, and shared JS
    ├── index.html           # Virtual Exhibition landing page & featured collection
    ├── exhibition.html      # Filterable, searchable jewelry exhibition gallery
    ├── jewelry_detail.html  # Individual heirloom showcase & heritage story
    ├── login.html           # Patron login page
    ├── register.html        # New patron registration page
    ├── wishlist.html        # Saved bridal wishlist with "Move to Cart"
    ├── cart.html            # Shopping cart with quantity update & checkout summary
    ├── checkout.html        # Insured delivery details & 10% coupon application
    ├── order_success.html   # Order confirmation receipt
    ├── quiz.html            # Quiz landing hub & single-question interactive quiz UI
    ├── quiz_result.html     # Scored quiz result, 10% coupon reward, & answer review
    ├── my_coupons.html      # Patron's earned quiz coupons & expiry/status list
    └── dashboard.html       # User Dashboard (profile, 10% coupon, quiz history, wishlist, orders)
```

> **Note:** No `static/` folder is used; all CSS and JavaScript live cleanly inside the HTML templates, and all jewelry visuals render via crisp inline SVGs in `templates/_artwork.html`.

---

## 3. Amazon DynamoDB Database Design

All tables use **On-Demand capacity mode** (Pay-per-request) so beginners avoid provisioning errors and pay only for actual usage. Default region in `app.py`: `ap-south-1` (Mumbai).

| # | Table Name | Partition Key (Type) | Sort Key (Type) | Purpose & Key Attributes |
|---|---|---|---|---|
| 1 | `SriAnandha_Users` | `email` (String) | *None* | Stores registered customer accounts (`user_id`, `full_name`, `phone`, `address`, `password_hash`, `quiz_passed`, `quiz_score`, `coupon_code`, `coupon_discount`, `coupon_used`, `coupon_issued_at`, `coupon_expires_at`, `created_at`). |
| 2 | `SriAnandha_Jewelry` | `item_id` (String) | *None* | Stores exhibition pieces (`name`, `category`, `metal`, `weight_grams`, `price`, `occasion`, `craftsmanship`, `heritage_story`, `svg_type`, `in_stock`, `featured`). Auto-seeded by `app.py` on first run if empty. |
| 3 | `SriAnandha_Wishlist` | `user_email` (String) | `item_id` (String) | Stores items bookmarked by each patron (`name`, `category`, `metal`, `price`, `weight_grams`, `svg_type`, `added_at`). |
| 4 | `SriAnandha_Cart` | `user_email` (String) | `item_id` (String) | Stores active shopping cart items per patron (`name`, `category`, `metal`, `price`, `weight_grams`, `quantity`, `svg_type`, `updated_at`). |
| 5 | `SriAnandha_Orders` | `user_email` (String) | `order_id` (String) | Stores placed orders (`customer_name`, `customer_phone`, `shipping_address`, `wedding_date`, `payment_method`, `items`, `subtotal`, `coupon_applied`, `discount_amount`, `total_amount`, `status`, `created_at`). |
| 6 | `SriAnandha_QuizResults` | `user_email` (String) | `attempt_id` (String) | Legacy/summary audit log of completed quiz attempts (`score`, `total`, `passed`, `coupon_code`, `attempted_at`). |
| 7 | `SriAnandha_QuizQuestions` | `question_id` (String) | *None* | Central 32-question South Indian jewelry question bank (`category`, `question`, `options`, `correct_answer`, `explanation`). Auto-seeded by `ensure_quiz_bank_seeded()`. |
| 8 | `SriAnandha_QuizAttempts` | `attempt_id` (String) | *None* | Tracks each quiz attempt (`user_id`, `user_email`, `question_ids`, `shuffled_options`, `answers`, `score`, `total`, `percentage`, `passed`, `status`, `coupon_code`, `created_at`, `submitted_at`). |
| 9 | `SriAnandha_Coupons` | `coupon_code` (String) | *None* | Stores unique 10% quiz reward coupons (`user_id`, `user_email`, `attempt_id`, `discount_percentage`, `status`, `created_at`, `expires_at`, `redeemed_at`, `redeemed_order_id`). |

---

## 4. How to Create DynamoDB Tables Manually in AWS Console

1. Sign in to the **AWS Management Console** and switch your top-right region selector to **Asia Pacific (Mumbai) `ap-south-1`** (or whichever region you set in `AWS_REGION`).
2. Open the **DynamoDB** service (`Services` -> `Database` -> `DynamoDB`).
3. Click **Create table** and repeat for each of the 9 tables below:

### Table 1: `SriAnandha_Users`
- **Table name:** `SriAnandha_Users`
- **Partition key:** `email` (Type: **String**)
- **Sort key:** Leave blank
- **Table settings:** Choose **Customize settings** -> **On-demand** capacity (or Default settings) -> Click **Create table**.

### Table 2: `SriAnandha_Jewelry`
- **Table name:** `SriAnandha_Jewelry`
- **Partition key:** `item_id` (Type: **String**)
- **Sort key:** Leave blank
- Click **Create table**.

### Table 3: `SriAnandha_Wishlist`
- **Table name:** `SriAnandha_Wishlist`
- **Partition key:** `user_email` (Type: **String**)
- **Sort key:** `item_id` (Type: **String**)
- Click **Create table**.

### Table 4: `SriAnandha_Cart`
- **Table name:** `SriAnandha_Cart`
- **Partition key:** `user_email` (Type: **String**)
- **Sort key:** `item_id` (Type: **String**)
- Click **Create table**.

### Table 5: `SriAnandha_Orders`
- **Table name:** `SriAnandha_Orders`
- **Partition key:** `user_email` (Type: **String**)
- **Sort key:** `order_id` (Type: **String**)
- Click **Create table**.

### Table 6: `SriAnandha_QuizResults`
- **Table name:** `SriAnandha_QuizResults`
- **Partition key:** `user_email` (Type: **String**)
- **Sort key:** `attempt_id` (Type: **String**)
- Click **Create table**.

### Table 7: `SriAnandha_QuizQuestions`
- **Table name:** `SriAnandha_QuizQuestions`
- **Partition key:** `question_id` (Type: **String**)
- **Sort key:** Leave blank
- Click **Create table**.

### Table 8: `SriAnandha_QuizAttempts`
- **Table name:** `SriAnandha_QuizAttempts`
- **Partition key:** `attempt_id` (Type: **String**)
- **Sort key:** Leave blank
- Click **Create table**.

### Table 9: `SriAnandha_Coupons`
- **Table name:** `SriAnandha_Coupons`
- **Partition key:** `coupon_code` (Type: **String**)
- **Sort key:** Leave blank
- Click **Create table**.

Wait until all 9 tables show status **Active**. When `app.py` starts, `ensure_catalog_seeded()` and `ensure_quiz_bank_seeded()` automatically populate `SriAnandha_Jewelry` (12 items) and `SriAnandha_QuizQuestions` (32 questions).

---

## 4A. South Indian Traditional Jewelry Quiz Architecture & Security

1. **Question Bank Design (`INITIAL_QUIZ_QUESTIONS` / `SriAnandha_QuizQuestions`):**
   - Contains **32 unique multiple-choice questions** (`Q001`–`Q032`) covering South Indian traditional gold jewelry, Telugu wedding jewelry (`Guttapusalu`, `Papidi Billa`, `Nallapusalu`, `Pachala Haram`, `Pusthelu`), Tamil traditional jewelry (`Lakshmi Kasu Mala`, `Manga Mala`, `Attigai`, `Oddiyanam`, `Rakodi`, `Thirumangalyam`), temple jewelry (`Kemp`, `Nakshi`, `Mayil`), earrings (`Jimikki`, `Mattal`, `Bugadi`), bangles (`Kappu`, `Matti Gajulu`), waist belts & anklets (`Kolusu`, `Metti`), and gemstones (`Navaratna`).
2. **Random Question Selection (`POST /quiz/start`):**
   - Uses Python's `random.SystemRandom().sample(bank, 10)` on the backend to pick **10 distinct questions** in a randomized order with zero duplicates.
   - Shuffles the 4 answer choices per question (`shuffled_options`) and stores the attempt in `SriAnandha_QuizAttempts` with `status = "IN_PROGRESS"`.
   - `GET /quiz/attempt/<attempt_id>` never renders `correct_answer` or `explanation` in HTML or JavaScript.
3. **Scoring & Coupon Generation (`POST /quiz/submit`):**
   - Server validates attempt ownership, checks `status == "IN_PROGRESS"`, and evaluates all 10 answers on the server (1 mark each, max 10).
   - Uses a DynamoDB conditional update (`ConditionExpression="attribute_exists(attempt_id) AND user_email = :ue AND #st = :in_prog"`) to prevent duplicate submissions or duplicate coupon minting.
   - Passing score is **8 / 10 (80%)**. Passing generates a unique `SAJ10-XXXXXX` coupon (`10%` discount, 30-day expiry) in `SriAnandha_Coupons` using `ConditionExpression="attribute_not_exists(coupon_code)"`, updates the patron's profile summary, and publishes an Amazon SNS notification.
   - Failing (`< 8/10`) displays the score, full correct answers with cultural explanations, and a **Retry Quiz** button for a new random 10-question attempt.
4. **Coupon Security at Checkout (`POST /checkout`):**
   - Validates coupon existence, authenticated `user_email` ownership, `ACTIVE` status, and UTC expiry timestamp exclusively on the server (`validate_user_coupon`).
   - Atomically marks the coupon `REDEEMED` via `db_redeem_coupon_atomic` using DynamoDB `ConditionExpression="attribute_exists(coupon_code) AND user_email = :ue AND #st = :active"`, preventing double redemption.

---

## 5. Amazon SNS Setup (Notifications)

1. Open **Amazon SNS** in the AWS Console (same region, e.g., `ap-south-1`).
2. Click **Topics** -> **Create topic**.
3. Select **Standard**, enter Name: `SriAnandhaJewelersAlerts`, and click **Create topic**.
4. Copy the generated **ARN** (e.g., `arn:aws:sns:ap-south-1:123456789012:SriAnandhaJewelersAlerts`).
5. Click **Create subscription**:
   - **Protocol:** `Email`
   - **Endpoint:** Your store owner or test email address
6. Open your email inbox and click **Confirm subscription**.
7. Pass the topic ARN to the Flask app via environment variable `SNS_TOPIC_ARN`.

---

## 6. AWS IAM Role Setup for Amazon EC2

Never store AWS access keys inside `app.py`. Instead, attach an **IAM Role** to your EC2 instance:

1. Open **IAM** in the AWS Console -> **Policies** -> **Create policy** -> **JSON** tab.
2. Paste this least-privilege policy (replace `ACCOUNT_ID` and `ap-south-1` if different):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "SriAnandhaDynamoDBAccess",
      "Effect": "Allow",
      "Action": [
        "dynamodb:BatchWriteItem",
        "dynamodb:DeleteItem",
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:Query",
        "dynamodb:Scan",
        "dynamodb:UpdateItem"
      ],
      "Resource": [
        "arn:aws:dynamodb:ap-south-1:ACCOUNT_ID:table/SriAnandha_Users",
        "arn:aws:dynamodb:ap-south-1:ACCOUNT_ID:table/SriAnandha_Jewelry",
        "arn:aws:dynamodb:ap-south-1:ACCOUNT_ID:table/SriAnandha_Wishlist",
        "arn:aws:dynamodb:ap-south-1:ACCOUNT_ID:table/SriAnandha_Cart",
        "arn:aws:dynamodb:ap-south-1:ACCOUNT_ID:table/SriAnandha_Orders",
        "arn:aws:dynamodb:ap-south-1:ACCOUNT_ID:table/SriAnandha_QuizResults",
        "arn:aws:dynamodb:ap-south-1:ACCOUNT_ID:table/SriAnandha_QuizQuestions",
        "arn:aws:dynamodb:ap-south-1:ACCOUNT_ID:table/SriAnandha_QuizAttempts",
        "arn:aws:dynamodb:ap-south-1:ACCOUNT_ID:table/SriAnandha_Coupons"
      ]
    },
    {
      "Sid": "SriAnandhaSNSPublish",
      "Effect": "Allow",
      "Action": [
        "sns:Publish"
      ],
      "Resource": "arn:aws:sns:ap-south-1:ACCOUNT_ID:SriAnandhaJewelersAlerts"
    }
  ]
}
```

3. Name the policy `SriAnandhaAppPolicy` and create it.
4. Go to **IAM** -> **Roles** -> **Create role**:
   - **Trusted entity type:** `AWS service`
   - **Use case:** `EC2`
   - Attach policy: `SriAnandhaAppPolicy`
   - Name the role: `SriAnandhaEC2Role`
5. Attach `SriAnandhaEC2Role` to your EC2 instance under **Actions -> Security -> Modify IAM role**.

---

## 7. Amazon EC2 Deployment Guide

1. **Launch an EC2 Instance:**
   - AMI: **Amazon Linux 2023** (or Ubuntu 24.04 LTS)
   - Instance type: `t2.micro` or `t3.micro` (Free Tier eligible)
   - Security Group Inbound Rules:
     - `SSH (22)` from Your IP
     - `Custom TCP (5000)` or `HTTP (80)` from `0.0.0.0/0`
   - Advanced Details -> **IAM instance profile:** Select `SriAnandhaEC2Role`.

2. **Connect via SSH & Install Dependencies:**

```bash
sudo dnf update -y
sudo dnf install -y python3 python3-pip git
cd /home/ec2-user
# Upload or clone your southINDIA project directory here
cd southINDIA
pip3 install -r requirements.txt
```

3. **Set Environment Variables & Seed/Run:**

```bash
export AWS_REGION="ap-south-1"
export SNS_TOPIC_ARN="arn:aws:sns:ap-south-1:ACCOUNT_ID:SriAnandhaJewelersAlerts"
export FLASK_SECRET_KEY="replace-with-a-long-random-secret"
export LOCAL_DEMO_MODE="false"

# Run in foreground for quick verification:
python3 app.py

# Or run in production with Gunicorn:
gunicorn --bind 0.0.0.0:5000 --workers 2 app:app
```

4. **Visit the Website:**
   Open `http://<EC2-PUBLIC-IP>:5000` in your browser!

---

## 8. Running Locally Without AWS (Optional Preview Mode)

If you want to preview and test the full web application on your local machine before setting up DynamoDB and SNS:

```powershell
pip install -r requirements.txt
$env:LOCAL_DEMO_MODE = "true"
python app.py
```

Open `http://127.0.0.1:5000`. Note that `LOCAL_DEMO_MODE=true` uses in-memory storage, while the default (`false`) connects directly to Amazon DynamoDB and Amazon SNS via `boto3`.

---

## 9. Application Routes Reference

| Route | Methods | Auth Required | Description |
|---|---|---|---|
| `/` | `GET` | No | Welcome / Login / Register / Continue as Guest page (shows Home once active) |
| `/home` | `GET` | No | Exhibition Home page (redirects unauthenticated visitors to Welcome) |
| `/guest` | `GET`, `POST` | No | Starts an isolated Guest Mode session and redirects to `/dashboard` |
| `/exhibition` | `GET` | No | Full jewelry catalog with category, search & sort filters |
| `/jewelry/<item_id>` | `GET` | No | Detailed heirloom showcase & heritage story |
| `/register` | `GET`, `POST` | No | Create account in `SriAnandha_Users`, trigger SNS alert & go to Dashboard |
| `/login` | `GET`, `POST` | No | Authenticate customer session & go to Dashboard |
| `/logout` | `GET` | No | Clear session and return to Welcome Gateway |
| `/profile` | `GET` | Yes | Protected Patron Profile page (blocked for Guests) |
| `/wishlist` | `GET` | Yes | View saved wishlist items |
| `/wishlist/add/<item_id>` | `POST` | Yes | Save piece to `SriAnandha_Wishlist` |
| `/wishlist/move-to-cart/<item_id>` | `POST` | Yes | Move piece from Wishlist to `SriAnandha_Cart` |
| `/wishlist/remove/<item_id>` | `POST` | Yes | Delete piece from `SriAnandha_Wishlist` |
| `/cart` | `GET` | Yes | View shopping cart & subtotal |
| `/cart/add/<item_id>` | `POST` | Yes | Add piece to `SriAnandha_Cart` |
| `/cart/update/<item_id>` | `POST` | Yes | Update item quantity in cart |
| `/cart/remove/<item_id>` | `POST` | Yes | Remove item from cart |
| `/quiz` | `GET` | No (User or Guest) | Quiz hub (rules, active coupons, attempts & Start Quiz button) |
| `/quiz/start` | `POST` | No (User or Guest) | Randomly sample 10 unique questions & create `IN_PROGRESS` attempt |
| `/quiz/attempt/<attempt_id>` | `GET` | No (Owner only) | Interactive single-question quiz view (no correct answers exposed) |
| `/quiz/submit` | `POST` | No (Owner only) | Server-side scoring; awards 10% coupon to registered winners (`>= 8/10`) |
| `/quiz/result/<attempt_id>` | `GET` | No (Owner only) | Quiz score, awarded coupon (registered), or explanations & retry CTA |
| `/my-coupons` | `GET` | Yes | View patron's earned coupons, expiry dates, and redemption status |
| `/checkout` | `GET`, `POST` | Yes | Validate & redeem 10% coupon atomically, save order in `SriAnandha_Orders`, send SNS |
| `/order-success/<order_id>` | `GET` | Yes | View confirmed order certificate |
| `/dashboard` | `GET` | User or Guest | Registered Dashboard (coupons, wishlist, orders) or Guest Dashboard (collection & quiz) |
| `/health` | `GET` | No | JSON health check for EC2 / Load Balancer |

---

## 10. Testing Instructions

1. **Automated Verification (Using the Project Virtual Environment):**
   - Activate `venv` or run with `d:\southINDIA\venv\Scripts\python.exe`.
   - Set `$env:LOCAL_DEMO_MODE = "true"` for fast local testing without AWS charges, or point to your AWS DynamoDB tables in `ap-south-1`.
2. **Manual End-to-End Checklist:**
   - **Registration & Login:** Register at `/register` and confirm redirect to `/dashboard`.
   - **Exhibition, Wishlist & Cart:** Browse `/exhibition`, filter categories, save an item to `/wishlist`, click **Move to Cart**, and verify `/cart`.
   - **Quiz Randomization & UI:** Click **Start Quiz** (`POST /quiz/start`), verify **Question 1 of 10** loads with **Previous** / **Next** / **Submit Quiz** buttons, navigate back and forth verifying selected options stay checked, and confirm `Ctrl+U` / DevTools shows no `correct_answer` or explanation strings.
   - **Scoring & Coupon Security:**
     - Submit `>= 8/10`: verify unique `SAJ10-XXXXXX` coupon is awarded, appears on `/dashboard` and `/my-coupons`, and applies a 10% discount at `/checkout`.
     - Attempt to reuse the same coupon on a second checkout: verify rejection (`already been redeemed`).
     - Submit `< 8/10` (e.g., `7/10`): verify no coupon is issued and `/quiz/result/<attempt_id>` shows explanations and **Retry Quiz**.
     - Attempt cross-user access to `/quiz/attempt/<id>` or another user's coupon code: verify `403` / rejection.

