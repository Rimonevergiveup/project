import requests

url = "http://127.0.0.1:8000/api/v1/lost/"
files = {'image': ('test.jpg', b'dummydata', 'image/jpeg')}
data = {
    'full_name': 'John Doe',
    'age': 25,
    'gender': 'Male',
    'division': 'Dhaka',
    'district': 'Dhaka',
    'description': 'Lost person',
    'last_seen_date': '',
    'last_seen_location': '',
    'contact_number': '',
}

response = requests.post(url, data=data, files=files, headers={'Authorization': 'Bearer YOUR_TOKEN'})
print(response.status_code)
print(response.json())
