"""Exercise a customer and administrator journey against the dedicated PostgreSQL fixture."""
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import delete
from app.infrastructure.models import User
from app.infrastructure.security import hash_password
from test_booking_api import booking_env


def test_full_api_journey(booking_env):
    client, factory, ids, body = booking_env
    password = 'temporary-test-password'
    with factory.begin() as session:
        for key in ('user', 'admin'):
            session.get(User, ids[key]).password_hash = hash_password(password)
        emails = {key: session.get(User, ids[key]).email for key in ('user', 'admin')}
    other_id = None
    try:
        other = {'name': 'Integration customer', 'email': f'{uuid4().hex}@example.com', 'password': password}
        registered = client.post('/api/v1/auth/register', json=other)
        assert registered.status_code == 201
        other_id = registered.json()['id']
        assert client.post('/api/v1/auth/register', json=other).status_code == 409
        assert client.post('/api/v1/auth/login', json={'email': emails['user'], 'password': 'wrong'}).status_code == 401
        def login(email):
            response = client.post('/api/v1/auth/login', json={'email': email, 'password': password})
            assert response.status_code == 200
            return {'Authorization': 'Bearer ' + response.json()['access_token']}
        customer, admin, outsider = login(emails['user']), login(emails['admin']), login(other['email'])
        assert client.get('/api/v1/bookings').status_code == 401
        assert client.get('/api/v1/admin/bookings', headers=customer).status_code == 403
        today = datetime.now(ZoneInfo('Europe/Kyiv')).date()
        stay = {**body, 'check_in': today.isoformat(), 'check_out': (today + timedelta(days=1)).isoformat()}
        rooms = client.get('/api/v1/rooms', params={'capacity': 2, 'check_in': stay['check_in'], 'check_out': stay['check_out'], 'page_size': 100})
        assert rooms.status_code == 200 and any(r['id'] == str(ids['room']) for r in rooms.json()['items'])
        assert client.post('/api/v1/bookings/preview', headers=customer, json={**stay, 'check_out': stay['check_in']}).status_code == 422
        preview = client.post('/api/v1/bookings/preview', headers=customer, json=stay)
        assert preview.status_code == 200
        created = client.post('/api/v1/bookings', headers=customer, json=stay)
        assert created.status_code == 201 and created.json()['total'] == preview.json()['total']
        booking = created.json()
        url = '/api/v1/bookings/' + booking['id']
        admin_url = '/api/v1/admin/bookings/' + booking['id']
        assert client.get(url, headers=outsider).status_code == 403
        assert client.get(url, headers=customer).status_code == 200
        assert any(x['id'] == booking['id'] for x in client.get('/api/v1/bookings', headers=customer).json()['items'])
        assert client.post('/api/v1/bookings', headers=customer, json=stay).status_code == 409
        extended = client.post(url + '/extend', headers=customer, json={'check_out': (today + timedelta(days=2)).isoformat()})
        assert extended.status_code == 200 and extended.json()['nightly_rates'][0] == booking['nightly_rates'][0]
        future = {**stay, 'check_in': (today + timedelta(days=10)).isoformat(), 'check_out': (today + timedelta(days=11)).isoformat()}
        cancel = client.post('/api/v1/bookings', headers=customer, json=future)
        assert cancel.status_code == 201
        assert client.post('/api/v1/bookings/' + cancel.json()['id'] + '/cancel', headers=customer).status_code == 200
        assert client.post(admin_url + '/check-in', headers=admin).status_code == 409
        room_url = f'/api/v1/admin/rooms/{ids["room"]}'
        assert client.patch(room_url, headers=admin, json={'is_active': False}).status_code == 409
        assert client.delete(room_url, headers=admin).status_code == 409
        for action in ('confirm', 'check-in', 'check-out'):
            response = client.post(admin_url + '/' + action, headers=admin)
            assert response.status_code == 200
        assert response.json()['status'] == 'Completed'
        assert client.post(admin_url + '/check-out', headers=admin).status_code == 409
        transactions = client.get('/api/v1/loyalty/transactions', headers=customer).json()['items']
        assert len(transactions) == 1 and transactions[0]['points'] == int(Decimal(response.json()['total']) * Decimal('0.05'))
        assert client.get('/api/v1/loyalty', headers=customer).json()['balance'] == transactions[0]['points']
        notices = client.get('/api/v1/notifications', headers=customer).json()['items']
        assert len(notices) >= 5
        assert client.patch('/api/v1/notifications/' + notices[0]['id'] + '/read', headers=customer).json()['read_at'] is not None
        assert client.patch('/api/v1/profile', headers=customer, json={'name': 'Updated customer'}).json()['name'] == 'Updated customer'
        params = {'start': today.replace(day=1).isoformat(), 'end': (today + timedelta(days=1)).isoformat()}
        for report in ('occupancy', 'monthly-revenue', 'category-popularity', 'returning-customers'):
            assert client.get('/api/v1/admin/reports/' + report, headers=admin, params=params).status_code == 200
    finally:
        if other_id:
            with factory.begin() as session:
                session.execute(delete(User).where(User.id == other_id))
