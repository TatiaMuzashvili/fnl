# მოდულების იმპორტი
import os
import sys
from PyQt5.QtWidgets import QApplication, QStyleFactory
from database.database_manager import DatabaseManager
from services.auth_service import AuthService
from ui.login_window import LoginWindow


# სტილების ჩატვირთვა UI-სთვის
def load_stylesheet(app):
    # დირექტორიის პოვნა სადაც main.py-ა, აპლიკაციის უსაფრთხოდ გასაშვებად
    current_dir = os.path.dirname(os.path.abspath(__file__))
    # ვაკავშირებთ style.qss-თან
    style_path = os.path.join(current_dir, "styles", "style.qss")

    # თუ კავშირი დამყარდა ui სტილით ჩაიტვირთება, თუ არადა აპლიკაცია არ გაქრაშავს
    if os.path.exists(style_path):
        with open(style_path, "r", encoding="utf-8") as style_file:
            app.setStyleSheet(style_file.read())

# აქიდან ეშვება აპლიკაცია
def main():
    # აქიდან იწყება აპლიკაცია
    app = QApplication(sys.argv)
    app.setStyle(QStyleFactory.create("Fusion"))
    load_stylesheet(app)

    # იქმნება მონაცემთა ბაზა, რომელსაც ასევე იყენებს ავტორიზაციის კლასიც
    db_manager = DatabaseManager()
    auth_service = AuthService(db_manager)

    # ხდის აპლიკაციას ხილვადს მომხმარებლისთვის
    window = LoginWindow(auth_service, db_manager)
    window.show()

    # ელოდება საჭირო ინფუთს და შემდეგ ხურავს აპლიკაციას
    sys.exit(app.exec_())

# თუ კოდი გაეშვება main.py-დან აპლიკაციაც ავტომატურად ამუშავდება
if __name__ == "__main__":
    main()
