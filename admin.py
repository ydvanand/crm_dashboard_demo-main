# # admin.py
# from flask import Blueprint, render_template, redirect, url_for, flash
# from flask_login import login_required, current_user
# from models import db, User, Lead

# admin_bp = Blueprint('admin', __name__, url_prefix='/admin')

# # Admin dashboard
# @admin_bp.route('/dashboard')
# @login_required
# def admin_dashboard():
#     if current_user.username != 'admin':
#         flash('Unauthorized access!', 'danger')
#         return redirect(url_for('dashboard'))

#     leads = Lead.query.all()
#     users = User.query.all()
#     stats = {
#         'total_leads': len(leads),
#         'new_leads': Lead.query.filter_by(status='New').count(),
#         'converted_leads': Lead.query.filter_by(status='Converted').count(),
#         'conversion_rate': f"{(Lead.query.filter_by(status='Converted').count() / len(leads) * 100) if leads else 0:.2f}%"
#     }
#     return render_template('admin_dashboard.html', leads=leads, users=users, stats=stats)

# # Delete user
# @admin_bp.route('/delete_user/<int:user_id>', methods=['GET', 'POST'])
# @login_required
# def delete_user(user_id):
#     if current_user.username != 'admin':
#         flash('Unauthorized action!', 'danger')
#         return redirect(url_for('dashboard'))

#     user = User.query.get_or_404(user_id)
#     if user.username == 'admin':
#         flash('Cannot delete admin user!', 'warning')
#         return redirect(url_for('admin.admin_dashboard'))

#     db.session.delete(user)
#     db.session.commit()
#     flash(f'User {user.username} deleted successfully!', 'success')
#     return redirect(url_for('admin.admin_dashboard'))
