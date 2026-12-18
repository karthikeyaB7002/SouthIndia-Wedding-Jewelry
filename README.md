 
# 💎 Sri Anandha Jewelers
### Virtual Jewelry Exhibition & Online Shopping Platform

<p align="center">
  **Where Traditional South Indian Jewelry Meets Modern Technology**
</p>

Sri Anandha Jewelers is a web-based virtual jewelry exhibition and e-commerce platform designed to showcase traditional South Indian wedding jewelry through an attractive and interactive digital experience.

The platform allows users to explore jewelry collections, view product details, manage wishlists and shopping carts, and participate in an interactive jewelry knowledge quiz to earn exclusive shopping rewards.

---

## 🌟 Key Features

## 🌟 Key Features

### 🔐 User Authentication
- User registration and login functionality.
- Secure account-based access.
- Guest mode to explore selected website features.
- Personalized user dashboard.

### 💎 Virtual Jewelry Exhibition
- Explore traditional South Indian wedding jewelry.
- Attractive product layouts and images.
- Product details and descriptions.
- Organized jewelry collections.

### ❤️ Wishlist & Shopping Cart
- Add favorite jewelry products to the wishlist.
- Remove or manage saved products.
- Add products to the shopping cart.
- Review selected products before checkout.

### 🧠 Interactive Jewelry Quiz
- Question bank containing 32+ questions.
- Random selection of 10 questions per attempt.
- Multiple-choice questions.
- Automatic score calculation.
- Minimum passing score of 8/10.

### 🎁 Reward & Coupon System
- Earn a 10% discount coupon after passing the quiz.
- Save earned coupons to the user's account.
- Display available coupons on the dashboard.

### 👤 User Dashboard
- View profile information.
- Access wishlist items.
- Manage shopping cart.
- View earned discount coupons.

## 🏗️ System Architecture

The application follows a client-server architecture with AWS cloud integration.

```text
                  USER
                    |
                    v
               WEB BROWSER
                    |
                    v
             FRONTEND INTERFACE
             HTML / CSS / JS
                    |
                    v
              FLASK BACKEND
                    |
                    v
                BOTO3 SDK
                    |
                    v
              AWS SERVICES
                /      \
               /        \
          DynamoDB      IAM
                    |
                    v
                EC2 HOSTING
```

### Architecture Overview

1. Users interact with the application through a web browser.
2. The frontend handles the website interface and user interactions.
3. Flask processes requests and manages application logic.
4. Boto3 connects the backend with AWS services.
5. Amazon DynamoDB manages application data.
6. AWS IAM controls access permissions.
7. Amazon EC2 provides the cloud hosting environment.

---

## 🧠 Jewelry Quiz – Working Process

The quiz makes the shopping experience more engaging by introducing traditional jewelry knowledge.

**Quiz workflow:**

1. The application loads the available question bank.
2. Ten questions are randomly selected.
3. Users answer the multiple-choice questions.
4. The application calculates the final score.
5. Users scoring at least 8 out of 10 qualify for a 10% discount coupon.
6. The earned coupon is saved to the user's account and displayed on the dashboard.

| Quiz Configuration | Details |
|---|---|
| Total Question Bank | 32+ |
| Questions Per Attempt | 10 |
| Passing Score | 8/10 |
| Reward | 10% Discount |
| Question Selection | Random |
| Question Format | Multiple Choice |

---

## 📂 Project Structure

```text
Sri-Anandha-Jewelers/
│
├── app.py
├── templates/
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   ├── products.html
│   ├── wishlist.html
│   ├── cart.html
│   ├── checkout.html
│   └── quiz.html
│
├── static/
│   ├── css/
│   ├── js/
│   └── images/
│
├── requirements.txt
├── .gitignore
└── README.md
```

*Note: This is a reference structure. Update it to match your actual project directories and filenames.*

---

## ⚙️ Installation & Setup

Follow these steps to run the project locally.

### Prerequisites

- Python 3.x
- Visual Studio Code
- Git
- AWS account (if using AWS integration)

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR-USERNAME/Sri-Anandha-Jewelers.git
```

### 2. Navigate to the Project Folder

```bash
cd Sri-Anandha-Jewelers
```

### 3. Create a Virtual Environment

```bash
python -m venv venv
```

### 4. Activate Virtual Environment

For Windows PowerShell:

```powershell
.\venv\Scripts\Activate.ps1
```

### 5. Install Dependencies

```bash
pip install -r requirements.txt
```

### 6. Configure Environment Variables

Configure the required application settings and AWS credentials.

Example:

```env
FLASK_SECRET_KEY=your-secret-key
AWS_REGION=your-aws-region
```

Never upload passwords, secret keys, or AWS credentials to GitHub.

### 7. Run the Application

```bash
python app.py
```

Open the following address in your browser:

**http://127.0.0.1:5000/**

---

## ☁️ AWS Cloud Integration

The application uses AWS services to support cloud-based data management and hosting.

- **Amazon DynamoDB:** Stores user, product, wishlist, cart, quiz, and coupon information as configured.
- **AWS IAM:** Manages access permissions for AWS resources.
- **Boto3:** Provides communication between the Python application and AWS services.
- **Amazon EC2:** Provides infrastructure for hosting the web application.

For production deployment, use an appropriate IAM role and a production-ready Flask hosting configuration.

---

## 🔮 Future Enhancements

The project can be extended with additional features to improve the customer experience.

- **AI-Based Recommendations:** Suggest jewelry based on customer interests.
- **Augmented Reality:** Enable virtual jewelry try-on.
- **Advanced 3D Visualization:** Display realistic 3D jewelry models with smooth 360-degree rotation.
- **Online Payment Gateway:** Support secure digital transactions.
- **Order Tracking:** Allow customers to monitor their purchases.
- **Admin Dashboard:** Manage products, users, inventory, and orders.
- **Advanced Search:** Filter jewelry by category, design, and price.

---

## 🎓 Learning Outcomes

Through this project, I aim to gain practical experience in:

- Full-stack web application development.
- Python and Flask backend development.
- Frontend design and user experience.
- NoSQL database integration.
- AWS cloud services and Boto3.
- User authentication and session management.
- E-commerce application development.
- Git and GitHub version control.

---

## 🤝 Contributing

Suggestions and contributions are welcome!

1. Fork this repository.
2. Create a new branch.
3. Make your changes.
4. Commit your improvements.
5. Submit a pull request.

---

## 👨‍💻 Developer

**Project Name:** Sri Anandha Jewelers – Virtual Jewelry Exhibition & Online Store

**Developer:** Bolisetty Karthikeya

**Department:** Computer Science and Engineering ( Artificial Intelligence & Machine Learning) (CSE/AIML)

**Project Category:** Full-Stack Web Development

**Domain:** E-Commerce | Cloud Computing | Web Technologies

**GitHub:** https://github.com/YOUR-USERNAME

---

<p align="center">

### 💎 Sri Anandha Jewelers

**Preserving Tradition. Embracing Technology.**

</p>
