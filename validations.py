import wtforms

class validateWithAttendance:
    """
    出欠状況に応じてフィールドの必須入力を検証するバリデータークラスです。
    参加しない（-1）場合は検証をスキップし、それ以外の場合は値が必須であることを確認します。
    """
    def __call__(self, form, field):
        """
        バリデーションを実行します。

        Args:
            form: 検証対象のフォームインスタンス。
            field: 検証対象のフィールドインスタンス。

        Raises:
            wtforms.ValidationError: 参加する設定であるにもかかわらず、フィールドが空の場合に発生します。
        """
        if form.attendance != None:
            print("Attendance value:", form.attendance.data)
            print("Field value:", field.data)
            if form.attendance.data != -1 and field.data is None:
                print("Attendance is not -1, skipping validation.")
                raise wtforms.ValidationError("参加者はこのフィールドを入力する必要があります。")