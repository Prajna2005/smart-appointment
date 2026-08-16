from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, SelectField, DateField, TextAreaField, IntegerField, FloatField
from wtforms.validators import DataRequired, Email, Length, Optional

class PatientLoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=4)])
    submit = SubmitField('Login')

class PatientRegisterForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=4)])
    age = IntegerField('Age', validators=[Optional()])
    gender = SelectField('Gender', choices=[('male','Male'), ('female','Female'), ('other','Other')], validators=[Optional()])
    phone = StringField('Phone Number', validators=[Optional()])
    submit = SubmitField('Register')

class AdminLoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=4)])
    submit = SubmitField('Login')

class DoctorLoginForm(FlaskForm):
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=4)])
    submit = SubmitField('Login')

class DoctorRegisterForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired()])
    email = StringField('Email', validators=[DataRequired(), Email()])
    password = PasswordField('Password', validators=[DataRequired(), Length(min=4)])
    qualification = StringField('Qualification', validators=[DataRequired()])
    years_experience = IntegerField('Years of Experience', validators=[DataRequired()])
    consultation_type = SelectField('Consultation Type', choices=[('online','Online'), ('offline','Offline'), ('both','Both')])
    consultation_fee = FloatField('Consultation Fee', validators=[DataRequired()])
    available_days = StringField('Available Days (e.g., Mon-Fri)', validators=[DataRequired()])
    contact_email = StringField('Contact Email', validators=[DataRequired(), Email()])
    contact_phone = StringField('Contact Phone', validators=[DataRequired()])
    bio = TextAreaField('Bio', validators=[Optional()])
    submit = SubmitField('Register')

class DoctorProfileForm(FlaskForm):
    specialization = StringField('Specialization', validators=[DataRequired()])
    qualification = StringField('Qualification', validators=[DataRequired()])
    years_experience = IntegerField('Years of Experience', validators=[DataRequired()])
    consultation_type = SelectField('Consultation Type', choices=[('online','Online'), ('offline','Offline'), ('both','Both')])
    consultation_fee = FloatField('Consultation Fee', validators=[DataRequired()])
    available_days = StringField('Available Days (e.g., Mon-Fri)', validators=[DataRequired()])
    contact_email = StringField('Contact Email', validators=[DataRequired(), Email()])
    contact_phone = StringField('Contact Phone', validators=[DataRequired()])
    bio = TextAreaField('Bio', validators=[Optional()])
    submit = SubmitField('Update Profile')

class ScheduleForm(FlaskForm):
    available_days = StringField('Available Days (e.g., Mon-Fri)', validators=[DataRequired()])
    slots_available = TextAreaField('Available Slots (comma-separated, e.g., 09:00,09:30,10:00,10:30,11:00,11:30,12:00,12:30,13:00,13:30,14:00,14:30,15:00,15:30,16:00,16:30)', validators=[DataRequired()])
    submit = SubmitField('Update Schedule')

class DoctorForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired()])
    specialization = StringField('Specialization', validators=[DataRequired()])
    slots_available = TextAreaField('Available Slots', validators=[DataRequired()])
    description = TextAreaField('Description', validators=[Optional()])
    image_url = StringField('Image URL', validators=[Optional()])
    submit = SubmitField('Save Doctor')

class BookingForm(FlaskForm):
    date = DateField('Date', validators=[DataRequired()], format='%Y-%m-%d')
    time = StringField('Time', validators=[DataRequired()])
    submit = SubmitField('Confirm Booking')
