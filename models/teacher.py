# მასწავლებლის მონაცემთა მოდელი
class Teacher:
    # ინახავს მასწავლებლის პირად და საკონტაქტო მონაცემებს
    def __init__(self, teacher_id, full_name, email=None, phone=None):
        self._teacher_id = teacher_id
        self._full_name = full_name
        self._email = email
        self._phone = phone

    @property
    def teacher_id(self):
        return self._teacher_id

    @property
    def full_name(self):
        return self._full_name

    @property
    def email(self):
        return self._email

    @property
    def phone(self):
        return self._phone
