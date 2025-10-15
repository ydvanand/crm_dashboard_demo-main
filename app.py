from flask import Flask, render_template, redirect, url_for, request, flash, send_file, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from models import db, User, Lead
from werkzeug.security import check_password_hash
from datetime import datetime, timedelta
import pandas as pd
from io import BytesIO

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///crm.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ----------------- User Login -----------------
@app.route('/', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username, is_admin=False).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')
    return render_template('login.html')


# ----------------- Admin Login -----------------
@app.route('/admin-login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        admin = User.query.filter_by(username=username, is_admin=True).first()
        if admin and check_password_hash(admin.password, password):
            login_user(admin)
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid admin credentials', 'danger')
    return render_template('admin_login.html')


# ----------------- User Dashboard -----------------
@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.is_admin:
        return redirect(url_for('admin_dashboard'))

    leads = Lead.query.all()
    stats = {
        'total_leads': len(leads),
        'appointments': Lead.query.filter_by(stage='New').count(),
        'quotes': Lead.query.filter_by(stage='Converted').count(),
        'customers': f"{(Lead.query.filter_by(stage='Converted').count() / len(leads) * 100) if leads else 0:.2f}%"
    }

    return render_template('dashboard.html', leads=leads, stats=stats)


# ----------------- Admin Dashboard -----------------
@app.route('/admin-dashboard', methods=['GET', 'POST'])
@login_required
def admin_dashboard():
    if not current_user.is_admin:
        flash('Access denied: Admins only', 'danger')
        return redirect(url_for('dashboard'))

    leads = Lead.query.all()
    users = User.query.all()

    today = datetime.now().date()
    start_today = datetime.combine(today, datetime.min.time())
    end_today = datetime.combine(today, datetime.max.time())
    start_week = datetime.combine(today - timedelta(days=today.weekday()), datetime.min.time())
    start_month = datetime.combine(today.replace(day=1), datetime.min.time())

    daily_leads = Lead.query.filter(Lead.since >= start_today, Lead.since <= end_today).count()
    weekly_leads = Lead.query.filter(Lead.since >= start_week).count()
    monthly_leads = Lead.query.filter(Lead.since >= start_month).count()

    stats = {
        'total_leads': len(leads),
        'appointments': Lead.query.filter_by(stage='New').count(),
        'quotes': Lead.query.filter_by(stage='Converted').count(),
        'customers': f"{(Lead.query.filter_by(stage='Converted').count() / len(leads) * 100) if leads else 0:.2f}%",
        'daily_leads': daily_leads,
        'weekly_leads': weekly_leads,
        'monthly_leads': monthly_leads
    }

    return render_template('admin_dashboard.html', leads=leads, users=users, stats=stats)


# ----------------- Endpoint for AJAX Stats -----------------
@app.route('/get_lead_stats')
@login_required
def get_lead_stats():
    today = datetime.now().date()
    start_today = datetime.combine(today, datetime.min.time())
    end_today = datetime.combine(today, datetime.max.time())
    start_week = datetime.combine(today - timedelta(days=today.weekday()), datetime.min.time())
    start_month = datetime.combine(today.replace(day=1), datetime.min.time())

    total_leads = Lead.query.count()
    leads_today = Lead.query.filter(Lead.since >= start_today, Lead.since <= end_today).count()
    leads_week = Lead.query.filter(Lead.since >= start_week).count()
    leads_month = Lead.query.filter(Lead.since >= start_month).count()

    return jsonify({
        "total": total_leads,
        "today": leads_today,
        "week": leads_week,
        "month": leads_month
    })


# ----------------- Export Leads to Excel -----------------
@app.route('/export-leads')
@login_required
def export_leads():
    if not current_user.is_admin:
        flash('Access denied', 'danger')
        return redirect(url_for('dashboard'))

    leads = Lead.query.all()
    if not leads:
        flash('No leads available to export.', 'warning')
        return redirect(url_for('admin_dashboard'))

    data = [{
        "Customer": lead.customer,
        "Email": lead.email,
        "Source": lead.source,
        "Stage": lead.stage,
        "Since": lead.since.strftime('%Y-%m-%d') if lead.since else '',
        "Last Talk": lead.last_talk.strftime('%Y-%m-%d') if lead.last_talk else '',
        "Next Requirements": lead.next_requirements,
        "Notes": lead.notes
    } for lead in leads]

    df = pd.DataFrame(data)
    output = BytesIO()
    df.to_excel(output, index=False, engine='openpyxl')
    output.seek(0)

    return send_file(
        output,
        download_name="leads_export.xlsx",
        as_attachment=True,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )


# ----------------- Bulk Upload Leads -----------------
def parse_date(value):
    """Convert Excel/CSV date string to Python datetime object"""
    if pd.isna(value) or value in [None, "-"]:
        return None
    if isinstance(value, datetime):
        return value
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"):
        try:
            return datetime.strptime(str(value), fmt)
        except:
            continue
    return None  # fallback for invalid format

@app.route("/upload_leads", methods=["POST"])
def upload_leads():
    file = request.files.get("file")
    if not file:
        return jsonify({"success": False, "error": "No file selected"})

    try:
        # Read Excel or CSV
        if file.filename.endswith(".xlsx"):
            df = pd.read_excel(file)
        elif file.filename.endswith(".csv"):
            df = pd.read_csv(file)
        else:
            return jsonify({"success": False, "error": "Invalid file type"})

        # Remove duplicate header rows
        df = df[df['Customer'].notna() & (df['Customer'] != 'Customer')]

        # Normalize column names
        df.columns = [c.strip() for c in df.columns]

        new_leads = []
        for _, row in df.iterrows():
            # Parse dates safely
            since = row.get("Since")
            if pd.isna(since) or since in ["", "Since"]:
                since = datetime.now().date()
            elif isinstance(since, str):
                try:
                    since = pd.to_datetime(since).date()
                except:
                    since = datetime.now().date()
            elif isinstance(since, pd.Timestamp):
                since = since.date()

            last_talk = row.get("Last Talk")
            if pd.isna(last_talk) or last_talk in ["", "Last Talk"]:
                last_talk = None
            elif isinstance(last_talk, str):
                try:
                    last_talk = pd.to_datetime(last_talk).date()
                except:
                    last_talk = None
            elif isinstance(last_talk, pd.Timestamp):
                last_talk = last_talk.date()

            lead = Lead(
                customer=row.get("Customer"),
                email=row.get("Email"),
                source=row.get("Source"),
                stage=row.get("Stage", "New"),
                since=since,
                last_talk=last_talk,
                next_requirements=row.get("Next Requirements"),
                notes=row.get("Notes")
            )
            db.session.add(lead)
            db.session.commit()

            new_leads.append({
                "id": lead.id,
                "customer": lead.customer,
                "email": lead.email,
                "source": lead.source,
                "stage": lead.stage,
                "since": str(lead.since),
                "last_talk": str(lead.last_talk) if lead.last_talk else '-',
                "next_requirements": lead.next_requirements,
                "notes": lead.notes
            })

        return jsonify({"success": True, "new_leads": new_leads})

    except Exception as e:
        return jsonify({"success": False, "error": str(e)})



# ----------------- Logout -----------------
@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


# ----------------- Add Lead -----------------
@app.route('/add-lead', methods=['GET', 'POST'])
@login_required
def add_lead():
    redirect_url = 'admin_dashboard' if current_user.is_admin else 'dashboard'

    if request.method == 'POST':
        lead = Lead(
            customer=request.form.get('customer'),
            email=request.form.get('email'),
            source=request.form.get('source'),
            stage=request.form.get('stage'),
            since=pd.to_datetime(request.form.get('since'), errors='coerce') if request.form.get('since') else datetime.now(),
            last_talk=pd.to_datetime(request.form.get('last_talk'), errors='coerce') if request.form.get('last_talk') else None,
            next_requirements=request.form.get('next_requirements'),
            notes=request.form.get('notes')
        )
        db.session.add(lead)
        db.session.commit()
        flash('Lead added successfully!', 'success')
        return redirect(url_for(redirect_url))

    return render_template('add_lead.html')


# ----------------- View Lead -----------------
@app.route('/view-lead/<int:lead_id>')
@login_required
def view_lead(lead_id):
    lead = db.session.get(Lead, lead_id)
    return render_template('view_lead.html', lead=lead)


# ----------------- Edit Lead -----------------
@app.route('/edit-lead/<int:lead_id>', methods=['GET', 'POST'])
@login_required
def edit_lead(lead_id):
    lead = db.session.get(Lead, lead_id)

    if request.method == 'POST':
        lead.customer = request.form.get('customer')
        lead.email = request.form.get('email')
        lead.source = request.form.get('source')
        lead.stage = request.form.get('stage')
        lead.since = pd.to_datetime(request.form.get('since'), errors='coerce') if request.form.get('since') else lead.since
        lead.last_talk = pd.to_datetime(request.form.get('last_talk'), errors='coerce') if request.form.get('last_talk') else lead.last_talk
        lead.next_requirements = request.form.get('next_requirements')
        lead.notes = request.form.get('notes')
        db.session.commit()
        flash('Lead updated successfully!', 'success')
        return redirect(url_for('admin_dashboard') if current_user.is_admin else url_for('dashboard'))

    return render_template('add_lead.html', lead=lead, edit=True)


# ----------------- Delete Lead -----------------
@app.route('/delete-lead/<int:lead_id>', methods=['POST'])
@login_required
def delete_lead(lead_id):
    if not current_user.is_admin:
        flash('Access denied', 'danger')
        return redirect(url_for('dashboard'))
    lead = db.session.get(Lead, lead_id)
    db.session.delete(lead)
    db.session.commit()
    flash('Lead deleted successfully!', 'success')
    return redirect(url_for('admin_dashboard'))


# ----------------- Delete User -----------------
@app.route('/delete-user/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    if not current_user.is_admin:
        flash('Access denied', 'danger')
        return redirect(url_for('dashboard'))
    user = db.session.get(User, user_id)
    db.session.delete(user)
    db.session.commit()
    flash('User deleted successfully!', 'success')
    return redirect(url_for('admin_dashboard'))


# ----------------- All Leads Page -----------------
@app.route('/leads')
@login_required
def all_leads():
    leads = Lead.query.all()
    categorized = {
        "Raw (Unqualified)": Lead.query.filter_by(stage="Raw").all(),
        "Rate list": Lead.query.filter_by(stage="Rate list").all(),
        "Hot": Lead.query.filter_by(stage="Hot").all(),
        "Cold": Lead.query.filter_by(stage="Cold").all(),
        "About to Final": Lead.query.filter_by(stage="About to Final").all(),
        "Mature": Lead.query.filter_by(stage="Mature").all(),
        "Inactive": Lead.query.filter_by(stage="Inactive").all(),
    }

    sort = request.args.get('sort', 'newest')
    if sort == 'newest':
        leads = Lead.query.order_by(Lead.since.desc()).all()
    elif sort == 'oldest':
        leads = Lead.query.order_by(Lead.since.asc()).all()

    stats = {
        "total_leads": len(leads),
        "appointments": Lead.query.filter_by(stage="New").count(),
        "hot_leads": len(categorized["Hot"]),
        "cold_leads": len(categorized["Cold"]),
        "converted_leads": Lead.query.filter_by(stage="Converted").count(),
    }

    return render_template("all_leads.html", leads=leads, categorized=categorized, stats=stats, sort=sort)


# ----------------- Run App -----------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5001)
