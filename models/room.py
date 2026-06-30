# აპლიკაციაში მხარდაჭერილი ოთახის ტიპები
LECTURE_HALL_ROOM_TYPE = "Lecture Hall"
COMPUTER_LAB_ROOM_TYPE = "Computer Lab"
ADMINISTRATIVE_ROOM_TYPE = "Administrative Room"
ROOM_TYPES = (
    LECTURE_HALL_ROOM_TYPE,
    COMPUTER_LAB_ROOM_TYPE,
    ADMINISTRATIVE_ROOM_TYPE,
)

# ლექციისთვის გამოსაყენებელი ოთახის ტიპები
LECTURE_ROOM_TYPES = (LECTURE_HALL_ROOM_TYPE, COMPUTER_LAB_ROOM_TYPE)


# აუდიტორიის მონაცემთა მოდელი
class Room:
    # ინახავს ოთახის მდებარეობას, ტევადობასა და ტიპს
    def __init__(self, room_id, room_number, building_id, capacity, room_type=None):
        self._room_id = room_id
        self._room_number = room_number
        self._building_id = building_id
        self._capacity = capacity
        self._room_type = room_type

    @property
    def room_id(self):
        return self._room_id

    @property
    def room_number(self):
        return self._room_number

    @property
    def capacity(self):
        return self._capacity

    @property
    def building_id(self):
        return self._building_id

    @property
    def room_type(self):
        return self._room_type
