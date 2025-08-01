from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os
import csv
from io import StringIO

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key'  # Replace with a secure key
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(os.path.dirname(__file__), 'instance',
                                                                    'interview.db').replace('\\', '/')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'


# Models
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)


class KeywordNote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    keyword = db.Column(db.String(100), nullable=False)
    note = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    # Updated to use Session.get() to address SQLAlchemy deprecation warning
    with db.session() as session:
        return session.get(User, int(user_id))


# Routes
@app.route('/')
@login_required
def index():
    return render_template('index.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('index'))
        flash('Invalid credentials')
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            flash('Username already exists')
        else:
            user = User(username=username, password_hash=generate_password_hash(password))
            db.session.add(user)
            db.session.commit()
            flash('Registration successful! Please log in.')
            return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))


@app.route('/admin', methods=['GET', 'POST'])
@login_required
def admin():
    if request.method == 'POST':
        if 'file' in request.files:
            file = request.files['file']
            if file.filename.endswith('.csv'):
                try:
                    stream = StringIO(file.stream.read().decode('utf-8'))
                    reader = csv.DictReader(stream)
                    if 'keyword' not in reader.fieldnames or 'note' not in reader.fieldnames:
                        flash('CSV must have "keyword" and "note" columns')
                        return redirect(url_for('admin'))

                    added = 0
                    for row in reader:
                        keyword = row['keyword'].strip()
                        note = row['note'].strip()
                        if keyword and note:
                            keyword_note = KeywordNote(user_id=current_user.id, keyword=keyword, note=note)
                            db.session.add(keyword_note)
                            added += 1
                    db.session.commit()
                    flash(f'Successfully added {added} keywords from CSV')
                except Exception as e:
                    flash(f'Error processing CSV: {str(e)}')
            else:
                flash('Please upload a valid CSV file')
            return redirect(url_for('admin'))
        else:
            keyword = request.form['keyword']
            note = request.form['note']
            if keyword and note:
                keyword_note = KeywordNote(user_id=current_user.id, keyword=keyword, note=note)
                db.session.add(keyword_note)
                db.session.commit()
                flash('Keyword and note added!')
            else:
                flash('Keyword and note cannot be empty')
            return redirect(url_for('admin'))
    keywords = KeywordNote.query.filter_by(user_id=current_user.id).all()
    return render_template('admin.html', keywords=keywords)


@app.route('/delete_keyword/<int:id>', methods=['POST'])
@login_required
def delete_keyword(id):
    keyword = KeywordNote.query.get_or_404(id)
    if keyword.user_id == current_user.id:
        db.session.delete(keyword)
        db.session.commit()
        flash('Keyword deleted!')
    return redirect(url_for('admin'))


@app.route('/api/keywords')
@login_required
def get_keywords():
    keywords = KeywordNote.query.filter_by(user_id=current_user.id).all()
    return jsonify([{'id': k.id, 'keyword': k.keyword, 'note': k.note} for k in keywords])


# Database initialization
def init_db():
    with app.app_context():
        db.create_all()


if __name__ == '__main__':
    os.makedirs('instance', exist_ok=True)
    init_db()
    app.run(debug=True)