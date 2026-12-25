import os
import pandas as pd
import requests
import streamlit as st

# Uses 'http://backend:8000' inside Docker, and 'http://127.0.0.1:8000' locally
BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8000")


st.set_page_config(
    page_title="LTIC Intern Management Platform",
    page_icon="🎓",
    layout="wide",
)

# --- INITIALIZE SESSION STATE ---
if "token" not in st.session_state:
    st.session_state.token = None

if "user" not in st.session_state:
    st.session_state.user = None

if "current_page" not in st.session_state:
    st.session_state.current_page = "📁 Dossier Management"

if "active_chat" not in st.session_state:
    st.session_state.active_chat = None

# --- MAIN TITLE ---
st.markdown(
    """
    # **🎓 LTIC Intern Management Platform**
    """,
    unsafe_allow_html=True,
)

# --- SIDEBAR: AUTHENTICATION & NAVIGATION ---
st.sidebar.markdown(
    """
    ## **🔑 Authentication**
    """,
    unsafe_allow_html=True,
)

if not st.session_state.token:
    auth_mode = st.sidebar.radio(
        "Choose Action",
        ["Log In", "Register"],
    )

    if auth_mode == "Log In":
        email = st.sidebar.text_input(
            "Email",
            value="admin@ltic.com",
        )
        password = st.sidebar.text_input(
            "Password",
            type="password",
            value="Password123!",
        )

        if st.sidebar.button(
            "Log In",
            use_container_width=True,
            type="primary",
        ):
            try:
                res = requests.post(
                    f"{BASE_URL}/login",
                    data={
                        "username": email,
                        "password": password,
                    },
                )

                if res.status_code == 200:
                    data = res.json()
                    st.session_state.token = data["access_token"]
                    st.session_state.user = {
                        "id": data["user_id"],
                        "role": data["role"],
                        "email": email,
                    }
                    st.sidebar.success(
                        f"Logged in as {data['role'].upper()}"
                    )
                    st.rerun()
                else:
                    st.sidebar.error("Invalid email or password.")

            except Exception as e:
                st.sidebar.error(f"Cannot connect to server: {e}")

    else:
        # Register Mode
        full_name = st.sidebar.text_input("Full Name")
        reg_email = st.sidebar.text_input("Email")
        reg_password = st.sidebar.text_input(
            "Password",
            type="password",
        )
        role = st.sidebar.selectbox(
            "Role",
            ["intern", "mentor", "admin"],
        )

        if st.sidebar.button(
            "Sign Up",
            use_container_width=True,
            type="primary",
        ):
            if not full_name or not reg_email or not reg_password:
                st.sidebar.warning("Please fill out all fields.")
            else:
                payload = {
                    "full_name": full_name,
                    "email": reg_email,
                    "password": reg_password,
                    "role": role,
                }

                try:
                    res = requests.post(
                        f"{BASE_URL}/register",
                        json=payload,
                    )

                    if res.status_code == 200:
                        st.sidebar.success(
                            "Account created successfully! You can now log in."
                        )
                    elif res.status_code == 400:
                        st.sidebar.error("Email already registered.")
                    else:
                        st.sidebar.error("Registration failed.")

                except Exception as e:
                    st.sidebar.error(f"Cannot connect to server: {e}")

else:
    u = st.session_state.user

    st.sidebar.info(
        f"User: **{u['email']}**\n\nRole: **{u['role'].upper()}**"
    )

    st.sidebar.divider()

    st.sidebar.markdown(
        """
        ## **📌 Navigation**
        """,
        unsafe_allow_html=True,
    )

    pages = [
        "📁 Dossier Management",
        "📋 Task Board",
        "🤖 AI Recommendations",
        "💬 Internal Messaging",
        "📊 Performance Analytics",
    ]

    for p in pages:
        is_active = st.session_state.current_page == p
        btn_type = "primary" if is_active else "secondary"

        if st.sidebar.button(
            p,
            key=f"nav_btn_{p}",
            use_container_width=True,
            type=btn_type,
        ):
            st.session_state.current_page = p
            st.session_state.active_chat = None
            st.rerun()

    st.sidebar.divider()

    if st.sidebar.button(
        "Log Out",
        use_container_width=True,
    ):
        st.session_state.token = None
        st.session_state.user = None
        st.session_state.current_page = "📁 Dossier Management"
        st.session_state.active_chat = None
        st.rerun()

# --- MAIN WORKSPACE AREA ---
if not st.session_state.token:
    st.info(
        "👈 Please log in or register an account in the sidebar to access the"
        " platform."
    )

else:
    headers = {
        "Authorization": f"Bearer {st.session_state.token}"
    }
    role = st.session_state.user["role"]

    try:
        res_interns = requests.get(
            f"{BASE_URL}/interns",
            headers=headers,
        )
        intern_list = (
            res_interns.json()
            if res_interns.status_code == 200
            else []
        )
    except Exception:
        intern_list = []

    intern_map = {
        f"{i['full_name']} ({i['email']})": i["id"]
        for i in intern_list
    }

    menu_choice = st.session_state.current_page

    # 1. DOSSIER MANAGEMENT
    if menu_choice == "📁 Dossier Management":
        st.markdown(
            """
            ## **📁 Intern Dossier Profile**
            """,
            unsafe_allow_html=True,
        )

        if not intern_map:
            st.info(
                "No intern accounts found in the database. Register an intern"
                " account in the sidebar."
            )

        else:
            selected_label = st.selectbox(
                "Select Intern",
                list(intern_map.keys()),
                key="dossier_select",
            )
            intern_id = intern_map[selected_label]

            res = requests.get(
                f"{BASE_URL}/dossiers/{intern_id}",
                headers=headers,
            )

            if res.status_code == 200:
                dossier = res.json()

                st.write(
                    f"**CV URL:** {dossier['cv_url'] or 'Not provided'}"
                )
                st.write(
                    f"**Skills:** {dossier['skills'] or 'None listed'}"
                )
                st.write(f"**Status:** `{dossier['status']}`")

                st.divider()
                st.subheader("Update Dossier Details")

                cv_url = st.text_input(
                    "CV Link",
                    value=dossier["cv_url"] or "",
                )
                skills = st.text_area(
                    "Skills (comma-separated)",
                    value=dossier["skills"] or "",
                )
                status_val = st.selectbox(
                    "Status",
                    ["active", "completed", "paused"],
                    index=[
                        "active",
                        "completed",
                        "paused",
                    ].index(dossier["status"]),
                )

                if st.button("Update Dossier"):
                    payload = {
                        "cv_url": cv_url,
                        "skills": skills,
                        "status": status_val,
                    }

                    update_res = requests.put(
                        f"{BASE_URL}/dossiers/{intern_id}",
                        json=payload,
                        headers=headers,
                    )

                    if update_res.status_code == 200:
                        st.success("Dossier updated successfully!")
                        st.rerun()
                    else:
                        st.error("Failed to update dossier.")

    # 2. TASK BOARD
    elif menu_choice == "📋 Task Board":
        st.markdown(
            """
            ## **📋 Intern Task Board**
            """,
            unsafe_allow_html=True,
        )

        if not intern_map:
            st.info("No intern accounts found.")

        else:
            selected_task_intern = st.selectbox(
                "Select Intern for Tasks",
                list(intern_map.keys()),
                key="task_select",
            )
            target_intern_id = intern_map[selected_task_intern]

            dos_res = requests.get(
                f"{BASE_URL}/dossiers/{target_intern_id}",
                headers=headers,
            )

            if dos_res.status_code == 200:
                dossier_id = dos_res.json()["id"]

                res = requests.get(
                    f"{BASE_URL}/tasks/dossier/{dossier_id}",
                    headers=headers,
                )

                if res.status_code == 200:
                    tasks = res.json()

                    if not tasks:
                        st.info("No tasks assigned to this intern yet.")

                    for t in tasks:
                        st.subheader(f"Task #{t['id']}: {t['title']}")

                        st.write(
                            f"**Status:** `{t['status']}` | "
                            f"**Due Date:** {t['due_date']}"
                        )
                        st.write(
                            f"**Description:** {t['description']}"
                        )
                        st.write(
                            f"**Feedback:** {t['feedback'] or 'None'}"
                        )

                        col_status, col_feed = st.columns(2)

                        with col_status:
                            new_st = st.selectbox(
                                "Update Status",
                                ["todo", "in_progress", "completed"],
                                key=f"status_{t['id']}",
                                index=[
                                    "todo",
                                    "in_progress",
                                    "completed",
                                ].index(t["status"]),
                            )

                        with col_feed:
                            new_fb = st.text_input(
                                "Add Feedback",
                                value=t["feedback"] or "",
                                key=f"feedback_{t['id']}",
                            )

                        if st.button(
                            "Save Task Update",
                            key=f"save_task_{t['id']}",
                        ):
                            patch_payload = {
                                "status": new_st,
                                "feedback": new_fb,
                            }

                            patch_res = requests.patch(
                                f"{BASE_URL}/tasks/{t['id']}",
                                json=patch_payload,
                                headers=headers,
                            )

                            if patch_res.status_code == 200:
                                st.success("Task updated!")
                                st.rerun()
                            else:
                                st.error("Failed to update task.")

                        st.divider()

            if role in ["admin", "mentor"]:
                st.divider()
                st.subheader("Assign New Task")

                title = st.text_input("Task Title")
                desc = st.text_area("Task Description")
                due = st.date_input("Due Date")

                if st.button("Assign Task"):
                    if not title:
                        st.warning("Task title is required.")

                    else:
                        dos_res = requests.get(
                            f"{BASE_URL}/dossiers/{target_intern_id}",
                            headers=headers,
                        )

                        if dos_res.status_code == 200:
                            dossier_id = dos_res.json()["id"]

                            payload = {
                                "dossier_id": dossier_id,
                                "mentor_id": st.session_state.user["id"],
                                "title": title,
                                "description": desc,
                                "due_date": str(due),
                            }

                            res = requests.post(
                                f"{BASE_URL}/tasks",
                                json=payload,
                                headers=headers,
                            )

                            if res.status_code == 200:
                                st.success("Task assigned successfully!")
                                st.rerun()
                            else:
                                st.error("Failed to assign task.")

    # 3. AI RECOMMENDATIONS
    elif menu_choice == "🤖 AI Recommendations":
        st.markdown(
            """
            ## **🤖 AI-Powered Project Matching**
            """,
            unsafe_allow_html=True,
        )

        if not intern_map:
            st.info("No intern accounts found in the database.")

        else:
            selected_rec_intern = st.selectbox(
                "Select Intern for AI Matching",
                list(intern_map.keys()),
                key="rec_select",
            )
            rec_intern_id = intern_map[selected_rec_intern]

            if st.button("⚡ Recalculate ML Match Scores"):
                res = requests.post(
                    f"{BASE_URL}/recommendations/generate/{rec_intern_id}",
                    headers=headers,
                )

                if res.status_code == 200:
                    st.success(
                        "Scikit-Learn TF-IDF vector matching updated!"
                    )
                    st.rerun()
                else:
                    st.error(
                        f"Error generating recommendations: {res.text}"
                    )

            rec_res = requests.get(
                f"{BASE_URL}/recommendations/{rec_intern_id}",
                headers=headers,
            )

            if rec_res.status_code == 200:
                recs = rec_res.json()

                if not recs:
                    st.warning(
                        "No recommendations generated yet. Click "
                        "'Recalculate ML Match Scores' above."
                    )

                else:
                    st.subheader("Ranked Project Matches")

                    for item in recs:
                        score = item["match_score"]

                        st.markdown(f"### {item['project_title']}")
                        st.progress(int(score) / 100)
                        st.write(
                            f"**Match Relevance Score:** `{score}%`"
                        )
                        st.divider()

    # 4. INTERNAL MESSAGING
    elif menu_choice == "💬 Internal Messaging":
        st.markdown(
            """
            ## **💬 Centralized Messaging Workspace**
            """,
            unsafe_allow_html=True,
        )

        if st.session_state.active_chat is None:
            st.subheader("Contacts & Conversations")

            res_convs = requests.get(
                f"{BASE_URL}/conversations",
                headers=headers,
            )

            if res_convs.status_code == 200:
                conversations = res_convs.json()
            else:
                st.error(
                    f"Backend Error ({res_convs.status_code}): "
                    f"{res_convs.text}"
                )
                conversations = []

            if not conversations:
                st.info(
                    "No other registered users found to message. Register "
                    "another user account in the sidebar to start chatting!"
                )

            else:
                for c in conversations:
                    has_unread = c["unread_count"] > 0
                    border_color = (
                        "#f59e0b" if has_unread else "#334155"
                    )

                    col_info, col_btn = st.columns([3, 1])

                    with col_info:
                        unread_badge = (
                            f" ✨ {c['unread_count']} NEW"
                            if has_unread
                            else ""
                        )

                        time_html = (
                            f'<br><small>⏰ {c["last_timestamp"]}</small>'
                            if c.get("last_timestamp")
                            else ""
                        )

                        st.markdown(
                            f"""
                            <div style="border-left: 4px solid {border_color};
                                        padding: 10px 15px;
                                        margin-bottom: 10px;
                                        background-color: rgba(128,128,128,0.05);
                                        border-radius: 4px;">
                                <b>👤 {c['full_name']}</b>
                                ({c['email']})
                                <span style="font-size: 0.8em; color: gray;">
                                    {c['role'].upper()} {unread_badge}
                                </span>
                                <br>
                                💬 <i>{c['last_message']}</i>
                                {time_html}
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

                    with col_btn:
                        st.write("")

                        btn_label = (
                            "💬 Open Chat"
                            if not has_unread
                            else "✨ View New"
                        )
                        btn_style = (
                            "primary" if has_unread else "secondary"
                        )

                        if st.button(
                            btn_label,
                            key=f"open_chat_{c['user_id']}",
                            use_container_width=True,
                            type=btn_style,
                        ):
                            st.session_state.active_chat = c
                            st.rerun()

                    st.divider()

        else:
            active_contact = st.session_state.active_chat

            if st.button("← Back to Contacts List"):
                st.session_state.active_chat = None
                st.rerun()

            st.markdown(
                f"### Chatting with: **{active_contact['full_name']}**"
                f" (`{active_contact['email']}`)"
            )
            st.divider()

            msg_res = requests.get(
                f"{BASE_URL}/messages/{active_contact['user_id']}",
                headers=headers,
            )

            if msg_res.status_code == 200:
                chat_history = msg_res.json()

                if not chat_history:
                    st.info(
                        "No message history with this user yet. Say hi below!"
                    )

                else:
                    for m in chat_history:
                        is_me = (
                            m["sender_id"] == st.session_state.user["id"]
                        )
                        sender_label = (
                            "You" if is_me else active_contact["full_name"]
                        )
                        avatar_icon = "👤" if is_me else "💬"

                        with st.chat_message(
                            "user" if is_me else "assistant",
                            avatar=avatar_icon,
                        ):
                            st.write(
                                f"**{sender_label}** (`{m['timestamp']}`)"
                            )
                            st.write(m["content"])

            if prompt := st.chat_input(
                f"Message {active_contact['full_name']}..."
            ):
                payload = {
                    "receiver_id": active_contact["user_id"],
                    "content": prompt,
                }

                send_res = requests.post(
                    f"{BASE_URL}/messages",
                    json=payload,
                    headers=headers,
                )

                if send_res.status_code == 200:
                    st.rerun()
                else:
                    st.error("Failed to send message.")

    # 5. PERFORMANCE ANALYTICS
    elif menu_choice == "📊 Performance Analytics":
        st.markdown(
            """
            ## **📊 Performance Analytics & System Metrics**
            """,
            unsafe_allow_html=True,
        )

        res_analytics = requests.get(
            f"{BASE_URL}/analytics/overview",
            headers=headers,
        )

        if res_analytics.status_code == 200:
            stats = res_analytics.json()

            m1, m2, m3, m4 = st.columns(4)

            m1.metric(
                "Registered Interns",
                stats["total_interns"],
            )
            m2.metric(
                "Active / Completed",
                f"{stats['active_internships']} / "
                f"{stats['completed_internships']}",
            )
            m3.metric(
                "Task Completion Rate",
                f"{stats['task_completion_rate']}%",
            )
            m4.metric(
                "Messages Exchanged",
                stats["total_messages"],
            )

            st.divider()

            col_chart1, col_chart2 = st.columns(2)

            with col_chart1:
                st.subheader("📋 Task Status Distribution")

                task_data = pd.DataFrame(
                    {
                        "Status": [
                            "Todo",
                            "In Progress",
                            "Completed",
                        ],
                        "Count": [
                            stats["todo_tasks"],
                            stats["in_progress_tasks"],
                            stats["completed_tasks"],
                        ],
                    }
                )

                st.bar_chart(
                    data=task_data,
                    x="Status",
                    y="Count",
                )

            with col_chart2:
                st.subheader("🤖 AI Matching Benchmark")

                st.metric(
                    "Average Project Match Score",
                    f"{stats['avg_match_score']}%",
                )

                st.write(
                    "This score represents the mean TF-IDF vector similarity "
                    "between intern skill profiles and available project "
                    "requirements."
                )

        else:
            st.error(
                "Could not fetch analytics overview data from backend."
            )