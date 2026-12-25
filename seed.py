
import requests

BASE_URL = "http://127.0.0.1:8000"


def run_seed():
    print("🌱 Seeding LTIC Platform Database...")

    user_ids = {}

    users = [
        {
            "full_name": "Hayder Admin",
            "email": "admin@ltic.com",
            "password": "Password123!",
            "role": "admin",
        },
        {
            "full_name": "Sarah Mentor",
            "email": "mentor@ltic.com",
            "password": "Password123!",
            "role": "mentor",
        },
        {
            "full_name": "Alex Intern",
            "email": "intern@ltic.com",
            "password": "Password123!",
            "role": "intern",
        },
    ]

    # 1. Register users and retrieve their IDs
    for user in users:
        try:
            response = requests.post(
                f"{BASE_URL}/register",
                json=user,
                timeout=10,
            )

            if response.status_code in (200, 201):
                data = response.json()
                user_ids[user["role"]] = data["id"]

                print(
                    f"[+] Created user: {user['full_name']} "
                    f"(ID: {data['id']})"
                )

            elif response.status_code == 400:
                # User may already exist; log in to retrieve their ID.
                login_response = requests.post(
                    f"{BASE_URL}/login",
                    data={
                        "username": user["email"],
                        "password": user["password"],
                    },
                    timeout=10,
                )

                if login_response.status_code == 200:
                    data = login_response.json()
                    user_ids[user["role"]] = data["user_id"]

                    print(
                        f"[*] User already exists: {user['email']} "
                        f"(ID: {data['user_id']})"
                    )
                else:
                    print(
                        f"[!] Could not log in as {user['email']}: "
                        f"{login_response.text}"
                    )

            else:
                print(
                    f"[!] Registration failed for {user['email']}: "
                    f"{response.status_code} - {response.text}"
                )

        except requests.RequestException as error:
            print(f"[!] API request failed: {error}")
            return

    # Stop if the required accounts could not be retrieved.
    if "mentor" not in user_ids or "intern" not in user_ids:
        print("[!] Missing mentor or intern account. Seeding stopped.")
        return

    # 2. Log in as the mentor to obtain a JWT token
    try:
        login_response = requests.post(
            f"{BASE_URL}/login",
            data={
                "username": "mentor@ltic.com",
                "password": "Password123!",
            },
            timeout=10,
        )

        if login_response.status_code != 200:
            print(
                f"[!] Mentor login failed: {login_response.text}"
            )
            return

        token = login_response.json().get("access_token")

        if not token:
            print("[!] No access token received.")
            return

        headers = {
            "Authorization": f"Bearer {token}"
        }

    except requests.RequestException as error:
        print(f"[!] Mentor login request failed: {error}")
        return

    mentor_id = user_ids["mentor"]
    intern_id = user_ids["intern"]

    # 3. Update the intern's dossier
    dossier_payload = {
        "cv_url": "https://example.com/alex-intern-cv.pdf",
        "skills": "python, fastapi, sql, machine learning, react",
        "status": "active",
    }

    try:
        response = requests.put(
            f"{BASE_URL}/dossiers/{intern_id}",
            json=dossier_payload,
            headers=headers,
            timeout=10,
        )

        if response.status_code == 200:
            print(
                f"[+] Updated intern dossier "
                f"(Intern ID: {intern_id})."
            )
        else:
            print(
                f"[!] Dossier update failed: "
                f"{response.status_code} - {response.text}"
            )

        # 4. Fetch the dossier to obtain its actual ID
        dossier_response = requests.get(
            f"{BASE_URL}/dossiers/{intern_id}",
            headers=headers,
            timeout=10,
        )

        if dossier_response.status_code != 200:
            print(
                f"[!] Could not retrieve dossier: "
                f"{dossier_response.text}"
            )
            return

        dossier_id = dossier_response.json()["id"]

        # 5. Create a sample task
        task_payload = {
            "dossier_id": dossier_id,
            "mentor_id": mentor_id,
            "title": "Build FastAPI Authentication",
            "description": (
                "Implement JWT endpoints and password hashing."
            ),
            "due_date": "2026-11-15",
        }

        task_response = requests.post(
            f"{BASE_URL}/tasks",
            json=task_payload,
            headers=headers,
            timeout=10,
        )

        if task_response.status_code in (200, 201):
            print("[+] Assigned initial task to intern.")
        else:
            print(
                f"[!] Task creation failed: "
                f"{task_response.status_code} - "
                f"{task_response.text}"
            )

        # 6. Generate project recommendations
        recommendation_response = requests.post(
            f"{BASE_URL}/recommendations/generate/{intern_id}",
            headers=headers,
            timeout=10,
        )

        if recommendation_response.status_code == 200:
            print("[+] Generated project recommendations.")

            for recommendation in recommendation_response.json():
                print(
                    f"    - {recommendation['project_title']}: "
                    f"{recommendation['match_score']}%"
                )
        else:
            print(
                f"[!] Recommendation generation failed: "
                f"{recommendation_response.status_code} - "
                f"{recommendation_response.text}"
            )

    except requests.RequestException as error:
        print(f"[!] API request failed: {error}")
        return

    print("\n✅ Seeding complete!")


if __name__ == "__main__":
    run_seed()
