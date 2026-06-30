# შენობის მონაცემთა მოდელი
class Building:
    # ინახავს შენობის იდენტიფიკატორსა და სახელს
    def __init__(self, building_id, name):
        self._building_id = building_id
        self._name = name

    @property
    def building_id(self):
        return self._building_id

    @property
    def name(self):
        return self._name
