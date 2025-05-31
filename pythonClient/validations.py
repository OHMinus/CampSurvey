import wtforms

class validateWithAttendance:
    def __call__(self, form, field):       
        if form.attendance != None:
            print("Attendance value:", form.attendance.data)
            print("Field value:", field.data)
            if form.attendance.data != -1 and field.data is None:
                print("Attendance is not -1, skipping validation.")
                raise wtforms.ValidationError("参加者はこのフィールドを入力する必要があります。")