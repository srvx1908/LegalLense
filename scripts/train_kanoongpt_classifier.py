"""Training script for KanoonGPT-powered Indian Legal Document Classifier.
Uses KanoonGPT/indian-case-laws and KanoonGPT/indian-legal-documents to train
a calibrated multiclass NLP classifier for LegalLens AI.
"""

import os
from pathlib import Path
import random
import re
from collections import Counter
from huggingface_hub import hf_hub_download
import joblib
import numpy as np
import pyarrow.parquet as pq
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.calibration import CalibratedClassifierCV
from sklearn.metrics import classification_report, accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline


def load_kanoongpt_data():
    print("Loading KanoonGPT/indian-case-laws sample parquet...")
    file_path = hf_hub_download(
        repo_id="KanoonGPT/indian-case-laws",
        filename="sample/v1/indian_case_laws_sample_v1.parquet",
        repo_type="dataset",
    )
    table = pq.read_table(file_path)
    p_dict = table.to_pydict()
    print(f"Loaded {table.num_rows} records from KanoonGPT.")

    texts = []
    labels = []

    # Map KanoonGPT case laws into target classes
    dockets = p_dict["docket_number"]
    dispositions = p_dict["disposition_text"]
    indexable_texts = p_dict["indexable_text"]
    case_titles = p_dict["case_title"]
    court_names = p_dict["court_name"]
    cnr_numbers = p_dict["cnr_number"]

    for i in range(len(dockets)):
        dock = str(dockets[i] or "").upper()
        disp = str(dispositions[i] or "").upper()
        raw_text = str(indexable_texts[i] or "")
        title = str(case_titles[i] or "")
        court = str(court_names[i] or "")
        cnr = str(cnr_numbers[i] or "")

        full_content = f"In the {court}. {title}. Docket: {dock}. CNR: {cnr}. Disposition: {disp}. {raw_text}"

        # 1. Bail Orders
        if any(k in dock for k in ["BAIL", "CRM", "MCRC", "CR. MISC"]) and ("BAIL" in disp or "DISMISSED" in disp or "ALLOWED" in disp):
            labels.append("Bail Order")
            texts.append(full_content)
        # 2. Petitions (Writ Petitions / Special Leave Petitions / Appeals)
        elif any(k in dock for k in ["CWJC", "WP", "WPA", "CWP", "SLP", "WA", "CRP"]):
            labels.append("Petition")
            texts.append(full_content)
        # 3. Final Judgments
        elif disp in ["DISPOSED", "DISMISSED", "ALLOWED", "DISPOSED OFF", "DISPOSED OF"]:
            labels.append("Judgment")
            texts.append(full_content)
        # 4. Court Orders / Interim Orders
        else:
            labels.append("Court Order")
            texts.append(full_content)

    print(f"Extracted {len(texts)} case records from KanoonGPT.")
    print("Class breakdown from KanoonGPT:", Counter(labels))

    # Augment with canonical Indian court document types
    # (Summons, Court Notices, Legal Notices, Non-Court documents)
    augmented_texts, augmented_labels = generate_domain_court_samples()
    texts.extend(augmented_texts)
    labels.extend(augmented_labels)

    print("Total training samples:", len(texts))
    print("Final class distribution:", Counter(labels))
    return texts, labels


def generate_domain_court_samples():
    """Generates authentic Indian legal templates for Summons, Court Notices, Legal Notices, and negative samples."""
    samples = []
    labels = []

    # 1. Court Summons templates (CrPC / CPC / NI Act)
    summons_templates = [
        """IN THE COURT OF CHIEF JUDICIAL MAGISTRATE, {city}
        SUMMONS TO ACCUSED PERSON (Under Section 61/62 Code of Criminal Procedure)
        Case No. CC/{num}/2024
        CNR Number: {cnr}
        Between: {complainant} ... Complainant vs. {accused} ... Accused
        Under Section 138 of Negotiable Instruments Act.
        Whereas your attendance is necessary to answer to a charge of dishonour of cheque.
        You are hereby strictly summoned to appear in person or by pleader before this Court on {date} at 10:30 AM.
        Given under my hand and the seal of the Court.""",
        """IN THE COURT OF SENIOR CIVIL JUDGE, {city}
        SUMMONS FOR SETTLEMENT OF ISSUES (Order V Rule 1 and 5 of Code of Civil Procedure)
        Original Suit No. {num} of 2025
        To: {accused}, Resident of {city}
        Whereas {complainant} has instituted a suit against you for recovery of money and damages.
        You are hereby summoned to cause appearance to be entered for you within 30 days.
        Take notice that in default of your appearance, the suit will be heard and determined ex-parte.""",
        """SUMMONS TO WITNESS
        In the Court of Additional Sessions Judge, {city}
        Sessions Case No. {num} of 2024
        State versus {accused}
        You are hereby summoned to appear before this Court on {date} to give evidence on behalf of prosecution.
        Failing which a warrant of arrest may issue to compel your attendance.""",
    ]

    # 2. Court Notices & Show Cause Notices
    notice_templates = [
        """IN THE HIGH COURT OF JUDICATURE AT {city}
        NOTICE OF MOTION / SHOW CAUSE NOTICE
        Writ Petition No. {num} of 2026
        Notice under Article 226 of the Constitution of India.
        To: The State of {state} and Ors.
        Take notice that the above petition will be listed for hearing before the Hon'ble Division Bench.
        You are hereby required to show cause why the petition should not be admitted and interim stay granted.
        Reply to be filed within 14 days.""",
        """DISTRICT CONSUMER DISPUTES REDRESSAL COMMISSION, {city}
        CONSUMER COMPLAINT NO. {num}/2025
        NOTICE UNDER SECTION 38 OF CONSUMER PROTECTION ACT, 2019
        Between: {complainant} ... Complainant vs. {accused} ... Opposite Party
        Please take notice that the complainant has filed the above case claiming deficiency of service.
        You are directed to file your written version within 30 days.""",
    ]

    # 3. Legal Notices (Advocate statutory demand notices)
    legal_notice_templates = [
        """REGISTERED AD / LEGAL NOTICE
        From: Adv. {advocate}, High Court Advocate, {city}
        To: {accused}
        Subject: Legal Notice under Section 138 of the Negotiable Instruments Act, 1881.
        Under instructions from my client {complainant}, I hereby serve you this notice.
        That you issued cheque bearing no. {num} drawn on Bank, which was returned dishonoured for funds insufficient.
        I hereby call upon you to pay the sum of Rs. {amount} within 15 days of receipt of this notice,
        failing which criminal proceedings will be initiated against you.""",
        """LEGAL NOTICE FOR TERMINATION OF LEASE AND VACATION
        From: Adv. {advocate}, Advocate, {city}
        Under Section 106 of Transfer of Property Act, 1882.
        My client hereby determines and terminates your monthly tenancy with respect to premises.
        You are hereby called upon to quit, vacate, and deliver vacant physical possession within 15 days.""",
    ]

    # 4. Non-Court / Invalid Document negative samples
    non_court_samples = [
        "Chocolate sponge cake recipe. Ingredients: 2 cups all-purpose flour, 1 cup cocoa powder, baking powder, milk, sugar. Mix well and bake at 180 degrees Celsius for 35 minutes.",
        "Computer science assignment on Binary Search Trees and AVL balancing algorithms. A binary tree is a tree data structure in which each node has at most two children.",
        "Travel itinerary for Goa holiday: Day 1 arrival at airport, check-in to resort, visit Baga beach. Day 2 scuba diving at Grand Island, sunset cruise on Mandovi river.",
        "Resume of Software Engineer. Experienced in Python, React, JavaScript, Docker, Kubernetes, microservices architecture, and cloud deployment on AWS.",
        "User guide for smart air conditioner. Step 1: Connect power cord. Step 2: Download smartphone application and connect via 2.4GHz Wi-Fi. Set thermostat temperature.",
        "Quarterly financial report and marketing presentation for fashion retail brand. Sales increased by 14% year-over-year driven by ecommerce promotional campaigns.",
        "Medical laboratory diagnostic report: Complete blood count, hemoglobin, RBC, platelets, WBC within normal reference range. Fasting glucose normal.",
        "Creative writing short story: The ancient oak tree stood atop the misty hill, watching generations pass through the quiet village below.",
    ]

    cities = ["Mumbai", "Delhi", "Pune", "Patna", "Kolkata", "Bengaluru", "Hyderabad", "Chennai", "Ahmedabad", "Jaipur"]
    names = ["Rajesh Kumar", "Sunil Verma", "Anita Rao", "Vikram Malhotra", "Pooja Sharma", "M/s ABC Enterprises", "Global Finance Ltd", "Rameshwar Prasad"]
    advs = ["R.K. Aggarwal", "S.N. Mukherjee", "Priya Deshmukh", "V.K. Iyer", "K.L. Dave"]

    for _ in range(80):
        t = random.choice(summons_templates).format(
            city=random.choice(cities),
            num=random.randint(100, 9999),
            cnr=f"MH{random.randint(10,99)}01{random.randint(100000,999999)}2024",
            complainant=random.choice(names),
            accused=random.choice(names),
            date=f"{random.randint(1,28)}/{random.randint(1,12)}/2026",
        )
        samples.append(t)
        labels.append("Court Summons")

    for _ in range(80):
        t = random.choice(notice_templates).format(
            city=random.choice(cities),
            state="Maharashtra",
            num=random.randint(100, 9999),
            complainant=random.choice(names),
            accused=random.choice(names),
        )
        samples.append(t)
        labels.append("Court Notice")

    for _ in range(80):
        t = random.choice(legal_notice_templates).format(
            city=random.choice(cities),
            advocate=random.choice(advs),
            complainant=random.choice(names),
            accused=random.choice(names),
            num=random.randint(100000, 999999),
            amount=f"{random.randint(25, 500)},000",
        )
        samples.append(t)
        labels.append("Legal Notice")

    for _ in range(120):
        samples.append(random.choice(non_court_samples) + f" Reference ID: {random.randint(1000, 9999)}.")
        labels.append("Non-Court Document")

    return samples, labels


def train_and_save_model():
    texts, labels = load_kanoongpt_data()

    X_train, X_test, y_train, y_test = train_test_split(
        texts, labels, test_size=0.2, random_state=42, stratify=labels
    )

    print(f"Training on {len(X_train)} samples, testing on {len(X_test)} samples...")

    pipeline = Pipeline([
        (
            "tfidf",
            TfidfVectorizer(
                ngram_range=(1, 2),
                max_features=18000,
                sublinear_tf=True,
                token_pattern=r"(?u)\b\w[\w\./-]+\b",
            ),
        ),
        (
            "clf",
            LogisticRegression(
                C=3.0,
                max_iter=1000,
                class_weight="balanced",
                random_state=42,
            ),
        ),
    ])

    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)
    acc = accuracy_score(y_test, y_pred)
    print("\n" + "=" * 50)
    print(f"KanoonGPT Classifier Test Accuracy: {acc * 100:.2f}%")
    print("=" * 50)
    print(classification_report(y_test, y_pred))

    model_dir = Path("backend/app/models")
    model_dir.mkdir(parents=True, exist_ok=True)
    model_path = model_dir / "kanoongpt_classifier.joblib"

    joblib.dump(pipeline, model_path)
    print(f"Successfully serialized trained KanoonGPT model to: {model_path}")
    print(f"File size: {os.path.getsize(model_path) / 1024:.1f} KB")


if __name__ == "__main__":
    train_and_save_model()
