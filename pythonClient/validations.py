class validateWithAttendance:
    def __call__(form, field):
        if field.raw_data and field.raw_data[0]:
            return
        
        if form.attendance != None:
            if form.attendance.data != -1:
                raise wtforms.ValidationError("参加者はこのフィールドを入力する必要があります。")
        
        return