import re
from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash
from models import db, EmergencyProfile, encrypt_text

bp = Blueprint("aman_medica", __name__)

PHONE_RE = re.compile(r"^\+?[0-9]{8,15}$")


def clean_phone(raw: str | None) -> str:
    if not raw:
        return ""
    return re.sub(r"[\s\-\(\)]", "", raw.strip())


@bp.route("/", methods=["GET"])
def home():
    return render_template("index.html")


@bp.route("/privacy", methods=["GET"])
def privacy():
    return render_template("privacy.html")


@bp.route("/activate/<tag_uid>", methods=["GET", "POST"])
@bp.route("/activate", methods=["GET", "POST"], defaults={"tag_uid": ""})
def activate(tag_uid: str):
    uid = (request.form.get("tag_uid") or tag_uid or "").strip().upper()
    existing = EmergencyProfile.query.filter_by(tag_uid=uid).first() if uid else None

    if existing and request.method == "GET":
        flash("هذا المعرّف مفعّل مسبقاً. يمكنك عرض الملف أو تعديله عبر رمز PIN.", "info")
        return redirect(url_for("aman_medica.emergency_view", tag_uid=uid))

    if request.method == "POST":
        if existing:
            flash("هذا المعرّف مسجّل مسبقاً ولا يمكن إنشاؤه مرة أخرى.", "error")
            return redirect(url_for("aman_medica.emergency_view", tag_uid=uid))

        full_name = (request.form.get("full_name") or "").strip()
        birth_date = (request.form.get("birth_date") or "").strip()
        blood_type = (request.form.get("blood_type") or "").strip()
        allergies = (request.form.get("allergies") or "").strip()
        chronic_conditions = (request.form.get("chronic_conditions") or "").strip()
        medications = (request.form.get("medications") or "").strip()
        urgent_notes = (request.form.get("urgent_notes") or "").strip()

        c1_name = (request.form.get("contact1_name") or "").strip()
        c1_rel = (request.form.get("contact1_relation") or "").strip()
        c1_phone = clean_phone(request.form.get("contact1_phone"))

        c2_name = (request.form.get("contact2_name") or "").strip()
        c2_rel = (request.form.get("contact2_relation") or "").strip()
        c2_phone = clean_phone(request.form.get("contact2_phone"))

        pin = (request.form.get("edit_pin") or "").strip()
        consent = request.form.get("consent") == "on"

        form_values = {
            "full_name": full_name,
            "birth_date": birth_date,
            "blood_type": blood_type,
            "allergies": allergies,
            "chronic_conditions": chronic_conditions,
            "medications": medications,
            "urgent_notes": urgent_notes,
            "contact1_name": c1_name,
            "contact1_relation": c1_rel,
            "contact1_phone": c1_phone,
            "contact2_name": c2_name,
            "contact2_relation": c2_rel,
            "contact2_phone": c2_phone,
        }

        if not uid or len(uid) < 4:
            flash("يرجى إدخال معرّف صحيح للأسورة أو البطاقة.", "error")
            return render_template("activate.html", tag_uid=uid, v=form_values), 400

        if not all([full_name, birth_date, blood_type, c1_name, c1_rel]):
            flash("يرجى تعبئة جميع الحقول الإلزامية.", "error")
            return render_template("activate.html", tag_uid=uid, v=form_values), 400

        if not PHONE_RE.match(c1_phone):
            flash("صيغة رقم الطوارئ الأساسي غير صحيحة.", "error")
            return render_template("activate.html", tag_uid=uid, v=form_values), 400

        if c2_phone and not PHONE_RE.match(c2_phone):
            flash("صيغة رقم الطوارئ الاحتياطي غير صحيحة.", "error")
            return render_template("activate.html", tag_uid=uid, v=form_values), 400

        if not pin.isdigit() or not (4 <= len(pin) <= 8):
            flash("رمز PIN يجب أن يتكون من 4 إلى 8 أرقام.", "error")
            return render_template("activate.html", tag_uid=uid, v=form_values), 400
        if not consent:
            flash("يجب الموافقة على عرض بيانات الطوارئ وسياسة الخصوصية قبل الحفظ.", "error")
            return render_template("activate.html", tag_uid=uid, v=form_values), 400

        profile = EmergencyProfile(
            tag_uid=uid,
            full_name_enc=encrypt_text(full_name),
            birth_date_enc=encrypt_text(birth_date),
            blood_type_enc=encrypt_text(blood_type),
            allergies_enc=encrypt_text(allergies),
            chronic_conditions_enc=encrypt_text(chronic_conditions),
            medications_enc=encrypt_text(medications),
            urgent_notes_enc=encrypt_text(urgent_notes),
            contact1_name_enc=encrypt_text(c1_name),
            contact1_relation_enc=encrypt_text(c1_rel),
            contact1_phone_enc=encrypt_text(c1_phone),
            contact2_name_enc=encrypt_text(c2_name),
            contact2_relation_enc=encrypt_text(c2_rel),
            contact2_phone_enc=encrypt_text(c2_phone),
            consent_accepted=True,
            consent_accepted_at=datetime.utcnow(),
        )
        profile.set_pin(pin)

        db.session.add(profile)
        db.session.commit()

        flash("تم تفعيل الملف الطبي وحفظ البيانات بنجاح.", "success")
        return redirect(url_for("aman_medica.emergency_view", tag_uid=uid))

    return render_template("activate.html", tag_uid=uid, v={})


@bp.route("/e/<tag_uid>", methods=["GET"])
def emergency_view(tag_uid: str):
    uid = (tag_uid or "").strip().upper()
    profile = EmergencyProfile.query.filter_by(tag_uid=uid).first()
    if not profile:
        return render_template("not_found.html", tag_uid=uid), 404

    data = profile.to_plain_dict()
    return render_template("emergency.html", p=data)


@bp.route("/edit/<tag_uid>", methods=["POST"])
def edit_profile(tag_uid: str):
    uid = (tag_uid or "").strip().upper()
    profile = EmergencyProfile.query.filter_by(tag_uid=uid).first_or_404()

    pin = (request.form.get("edit_pin") or "").strip()
    if not profile.check_pin(pin):
        flash("رمز PIN غير صحيح. لا يمكن تعديل البيانات.", "error")
        return redirect(url_for("aman_medica.emergency_view", tag_uid=uid))

    if request.form.get("full_name"):
        profile.full_name_enc = encrypt_text(request.form.get("full_name"))
    if request.form.get("birth_date"):
        profile.birth_date_enc = encrypt_text(request.form.get("birth_date"))
    if request.form.get("blood_type"):
        profile.blood_type_enc = encrypt_text(request.form.get("blood_type"))

    profile.allergies_enc = encrypt_text(request.form.get("allergies"))
    profile.chronic_conditions_enc = encrypt_text(request.form.get("chronic_conditions"))
    profile.medications_enc = encrypt_text(request.form.get("medications"))
    profile.urgent_notes_enc = encrypt_text(request.form.get("urgent_notes"))

    c1_phone = clean_phone(request.form.get("contact1_phone"))
    if c1_phone:
        if not PHONE_RE.match(c1_phone):
            flash("صيغة رقم الطوارئ الأساسي غير صحيحة.", "error")
            return redirect(url_for("aman_medica.emergency_view", tag_uid=uid))
        profile.contact1_phone_enc = encrypt_text(c1_phone)

    if request.form.get("contact1_name"):
        profile.contact1_name_enc = encrypt_text(request.form.get("contact1_name"))
    if request.form.get("contact1_relation"):
        profile.contact1_relation_enc = encrypt_text(request.form.get("contact1_relation"))

    c2_phone = clean_phone(request.form.get("contact2_phone"))
    if c2_phone and not PHONE_RE.match(c2_phone):
        flash("صيغة رقم الطوارئ الاحتياطي غير صحيحة.", "error")
        return redirect(url_for("aman_medica.emergency_view", tag_uid=uid))
    profile.contact2_name_enc = encrypt_text(request.form.get("contact2_name"))
    profile.contact2_relation_enc = encrypt_text(request.form.get("contact2_relation"))
    profile.contact2_phone_enc = encrypt_text(c2_phone)

    db.session.commit()
    flash("تم تحديث بيانات الطوارئ بنجاح.", "success")
    return redirect(url_for("aman_medica.emergency_view", tag_uid=uid))