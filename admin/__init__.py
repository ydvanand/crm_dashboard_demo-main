from flask import Blueprint, render_template
from flask_login import login_required

admin_bp = Blueprint('admin', __name__, template_folder='../templates')

@admin_bp.route('/dashboard')
@login_required
def admin_dashboard():
    return render_template('dashboard.html')
