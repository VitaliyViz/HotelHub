class CatalogService:
    def __init__(self, repository):
        self.repository = repository

    def rooms(self, filters, page, page_size):
        return self.repository.rooms(filters, page, page_size)

    def room(self, room_id):
        return self.repository.room(room_id)

    def categories(self, page, page_size):
        return self.repository.categories(page, page_size)

    def amenities(self, page, page_size):
        return self.repository.amenities(page, page_size)

    def services(self, page, page_size):
        return self.repository.services(page, page_size)
