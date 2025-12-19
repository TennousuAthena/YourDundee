from flask import Flask, request, Response, render_template_string
import sys
import io
# Set standard output to UTF-8
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
import os
import requests
from bs4 import BeautifulSoup
from icalendar import Calendar, Event
from datetime import datetime, timedelta
import pytz
import re
from flask import Flask, request, render_template_string, Response

app = Flask(__name__)

app = Flask(__name__)

# Parse week information
def parse_weeks(weeks_text):
    weeks = []
    # Handle ranges (e.g., 1-11)
    range_match = re.search(r'(\d+)-(\d+)', weeks_text)
    if range_match:
        start_week = int(range_match.group(1))
        end_week = int(range_match.group(2))
        weeks.extend(range(start_week, end_week + 1))
    
    # Handle comma-separated single weeks (e.g., 3, 7, 11)
    single_weeks = re.findall(r'(\d+)(?![^,\s]*-\d+)', weeks_text)
    for week in single_weeks:
        week_num = int(week)
        if week_num not in weeks:
            weeks.append(week_num)
    
    # Handle multiple ranges (e.g., 1-6, 10-11)
    multi_ranges = re.findall(r'(\d+)-(\d+),\s*(\d+)-(\d+)', weeks_text)
    for match in multi_ranges:
        start1, end1, start2, end2 = map(int, match)
        weeks.extend(range(start1, end1 + 1))
        weeks.extend(range(start2, end2 + 1))
    
    return sorted(list(set(weeks)))  # Remove duplicates and sort

# Parse timetable information from HTML
def parse_timetable_from_html(html_content, student_id):
    soup = BeautifulSoup(html_content, 'html.parser')
    timetable_data = []
    
    # Get start date information (extracted from page title)
    start_date_str = None
    header = soup.find('table', class_='header-5-args')
    if header:
        date_element = soup.find("span", class_='header-5-0-15')
        if date_element:
            start_date_str = date_element.text.strip().split(',')[0]

    if start_date_str:
        # Parse date format DD/MM/YY
        day, month, year = map(int, start_date_str.split('/'))
        start_date = datetime(2000+year, month, day)
    else:
        start_date = datetime(2025, 9, 22)
        
        raise ValueError(f"Failed to parse start date from HTML for student ID {student_id}")
    
    # Weekday mapping
    weekday_map = {
        'Monday': 0,
        'Tuesday': 1,
        'Wednesday': 2,
        'Thursday': 3,
        'Friday': 4,
        'Saturday': 5,
        'Sunday': 6
    }
    
    # Iterate through each day's timetable
    for day_section in soup.find_all('p'):
        day_label = day_section.find('span', class_='labelone')
        if day_label:
            day_name = day_label.text.strip()
            if day_name in weekday_map:
                # Get the corresponding table
                table = day_section.find_next('table', class_='spreadsheet')
                if table:
                    # Get all rows in the table
                    rows = table.find_all('tr')
                    # Skip the header
                    for row in rows[1:]:  # First row is header
                        cells = row.find_all('td')
                        if len(cells) >= 9:
                            activity = cells[0].text.strip()
                            module = cells[1].text.strip()
                            if module == '\xa0':  # Handle non-breaking space character
                                module = ''
                            
                            type_ = cells[2].text.strip()
                            start_time = cells[3].text.strip()
                            end_time = cells[4].text.strip()
                            duration = cells[5].text.strip()
                            weeks_text = cells[6].text.strip()
                            staff = cells[7].text.strip()
                            room = cells[8].text.strip()
                            
                            # Skip if course information is incomplete
                            if not start_time or not end_time or not weeks_text:
                                continue
                            
                            # Parse start and end times
                            start_hour, start_minute = map(int, start_time.split(':'))
                            end_hour, end_minute = map(int, end_time.split(':'))
                            
                            # Parse week information
                            weeks = parse_weeks(weeks_text)
                            
                            # Add course information
                            timetable_data.append({
                                'activity': activity,
                                'module': module,
                                'type': type_,
                                'start_hour': start_hour,
                                'start_minute': start_minute,
                                'end_hour': end_hour,
                                'end_minute': end_minute,
                                'weeks': weeks,
                                'staff': staff,
                                'room': room,
                                'weekday': weekday_map[day_name],
                                'start_date': start_date
                            })
    
    return timetable_data

# List of University of Dundee buildings with their full names
university_buildings = [
    '1 Airlie Place',
    '11 Airlie Place',
    '2 Airlie Place',
    '4 Airlie Place',
    '6 Airlie Place',
    '7 Airlie Place',
    '8-10 Airlie Place',
    'Bonar Hall',
    'Botanic Garden',
    'Carnegie Building',
    'Carnelley Building',
    'College Hall',
    'Computing Centre (UoD IT)',
    'Crawford Building',
    'Dalhousie Building',
    'Dental Hospital',
    'Discovery Centre',
    'DUSA - Dundee University Students\' Association',
    'Ewing Building',
    'Fleming Gym Building',
    'Frankland Building',
    'Fulton Building',
    'Harris Building',
    'Hawkhill House',
    'Library (Main)',
    'Matthew Building',
    'Medical Sciences Institute',
    'Ninewells Hospital',
    'Old Medical School',
    'Old Technical Institute',
    'Peters Building',
    'Queen Mother Building',
    'Scrymgeour Building',
    'Sir James Black Centre',
    'Tower Building',
    'Wellcome Trust Biocentre'
]

# Function to get building information from room code
def get_building_info(room):
    if not room:
        return ''
    
    # Clean up room string by removing content in parentheses and capacity information
    import re
    clean_room = re.sub(r'\s*\[cap\.\d+\]', '', room)
    clean_room = re.sub(r'\s*\([^)]*\)', '', clean_room).strip()
    
    # Manually get the first word from cleaned room code
    first_word = clean_room.split()[0] if clean_room else ''
    
    # Search through the building list for a match
    for building in university_buildings:
        # Check if building starts with the first word (case-insensitive)
        if building.lower().startswith(first_word.lower()):
            return building
        # Also check if the first part of the building name matches (in case of numbers followed by name)
        building_first_part = building.split()[0].replace('-', '')
        if building_first_part.lower() == first_word.lower():
            return building
    
    # If no match found, return empty string
    return ''

# Generate ICS content
def generate_ics_content(timetable_data, student_id):
    cal = Calendar()
    cal.add('prodid', '-//University of Dundee Timetable//mxm.dk//')
    cal.add('version', '2.0')
    
    timezone = pytz.timezone('Europe/London')
    
    for lesson in timetable_data:
        # Calculate the date for each week
        for week in lesson['weeks']:
            # Calculate weeks and weekdays from the start date
            # Logic for 2025/2026 Academic Year
            # Check if we are in the 2025/26 academic year (start date in Sep 2025)
            if lesson['start_date'].year == 2025 and lesson['start_date'].month == 9:
                if week >= 25:
                    # Semester 2 Exams (After Spring Vacation)
                    # Starts April 27, 2026 (Week 25)
                    base_date = datetime(2026, 4, 27)
                    days_offset = (week - 25) * 7 + lesson['weekday']
                    lesson_date = base_date + timedelta(days=days_offset)
                elif week >= 14:
                    # Semester 2 Teaching (After Winter Vacation)
                    # Starts January 19, 2026 (Week 14)
                    base_date = datetime(2026, 1, 19)
                    days_offset = (week - 14) * 7 + lesson['weekday']
                    lesson_date = base_date + timedelta(days=days_offset)
                else:
                    # Semester 1
                    days_offset = (week - 1) * 7 + lesson['weekday']
                    lesson_date = lesson['start_date'] + timedelta(days=days_offset)
            else:
                # Default calculation for other years
                days_offset = (week - 1) * 7 + lesson['weekday']
                lesson_date = lesson['start_date'] + timedelta(days=days_offset)
            
            # Create start and end times
            start_datetime = timezone.localize(datetime(
                lesson_date.year, lesson_date.month, lesson_date.day,
                lesson['start_hour'], lesson['start_minute']
            ))
            
            end_datetime = timezone.localize(datetime(
                lesson_date.year, lesson_date.month, lesson_date.day,
                lesson['end_hour'], lesson['end_minute']
            ))
            
            # Create event
            event = Event()
            event.add('summary', f"{lesson['module']} - {lesson['type']}")
            event.add('dtstart', start_datetime)
            event.add('dtend', end_datetime)
            event.add('dtstamp', datetime.now(timezone))
            
            # Add location with building information
            if lesson['room']:
                building_info = get_building_info(lesson['room'])
                if building_info:
                    # Combine room and building information
                    full_location = f"{building_info}, University of Dundee - {lesson['room']}"
                else:
                    full_location = lesson['room']
                event.add('location', full_location)
            
            description = f"Activity: {lesson['activity']}\n"
            if lesson['staff']:
                description += f"Staff: {lesson['staff']}\n"
            description += f"Week: {week}\n"
            description += f"Type: {lesson['type']}"
            event.add('description', description)
            
            # Add unique identifier
            event.add('uid', f"timetable-{student_id}-{start_datetime.strftime('%Y%m%d%H%M')}-{week}.ics")
            
            cal.add_component(event)
    
    return cal.to_ical()

# Download timetable HTML
def download_timetable_html(student_id):
    url = f'https://timetable.dundee.ac.uk:8086/reporting/textspreadsheet?objectclass=student+set&idtype=id&identifier={student_id}/2&t=SWSCUST+student+set+textspreadsheet&days=1-7&weeks=12-52&periods=1-28&template=SWSCUST+student+set+textspreadsheet'
    
    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()  # Check if request was successful
        return response.text
    except requests.exceptions.RequestException as e:
        print(f"Failed to download timetable: {e}")
        return None

# Home page
def home():
    return render_template_string('''
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>University of Dundee Timetable ICS Generator</title>
        <style>
            body { font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; }
            h1 { color: #333; }
            .form-group { margin-bottom: 20px; }
            input[type="text"] { padding: 10px; width: 100%; box-sizing: border-box; }
            button { padding: 10px 20px; background-color: #4CAF50; color: white; border: none; cursor: pointer; border-radius: 4px; }
            button:hover { background-color: #45a049; }
            .instruction { margin-top: 20px; padding: 15px; background-color: #f9f9f9; border-radius: 5px; }
            .subscription-url { margin-top: 20px; padding: 15px; background-color: #e8f5e8; border-radius: 5px; display: none; }
            .url-container { display: flex; align-items: center; gap: 10px; margin-top: 10px; }
            .url-input { flex: 1; padding: 8px; border: 1px solid #ddd; border-radius: 4px; background-color: #f9f9f9; }
            .copy-btn { padding: 8px 15px; background-color: #007bff; color: white; border: none; border-radius: 4px; cursor: pointer; }
            .copy-btn:hover { background-color: #0056b3; }
            .success-message { color: #28a745; font-size: 14px; margin-top: 5px; display: none; }
        </style>
    </head>
    <body>
        <h1>University of Dundee Timetable ICS Generator</h1>
        <form id="timetableForm">
            <div class="form-group">
                <label for="student_id">Enter your Student ID:</label>
                <input type="text" id="student_id" name="student_id" placeholder="e.g., 2540000" required>
            </div>
            <button type="submit">Generate ICS Subscription Link</button>
        </form>
        
        <div id="subscriptionUrl" class="subscription-url">
            <h3>Your ICS Subscription URL:</h3>
            <div class="url-container">
                 <input type="text" id="urlInput" class="url-input" readonly>
                 <button id="downloadBtn" class="copy-btn" style="background-color: #28a745; margin-right: 10px;">Download Calendar</button>
                 <button id="copyBtn" class="copy-btn">Copy URL</button>
             </div>
            <div id="successMessage" class="success-message">URL copied to clipboard!</div>
        </div>
        
        <div class="instruction">
            <h3>Instructions:</h3>
            <ol>
                <li>Enter your University of Dundee Student ID</li>
                <li>Click the generate button to get your ICS subscription link</li>
                <li>Copy the generated URL and add it to your calendar application (Google Calendar, Outlook, etc.)</li>
                <li>Your calendar will automatically sync with the latest timetable information</li>
            </ol>
        </div>
        
        <script>
            document.getElementById('timetableForm').addEventListener('submit', function(e) {
                e.preventDefault();
                const studentId = document.getElementById('student_id').value;
                if (studentId) {
                    const baseUrl = window.location.origin;
                    const subscriptionUrl = `${baseUrl}/timetable?student_id=${studentId}`;
                    
                    document.getElementById('urlInput').value = subscriptionUrl;
                    document.getElementById('subscriptionUrl').style.display = 'block';
                }
            });
            
            document.getElementById('downloadBtn').addEventListener('click', function() {
                 const studentId = document.getElementById('student_id').value;
                 if (studentId) {
                     const baseUrl = window.location.origin;
                     const downloadUrl = `${baseUrl}/timetable?student_id=${studentId}`;
                     
                     // Create a temporary link element and trigger download
                     const link = document.createElement('a');
                     link.href = downloadUrl;
                     link.download = `timetable_${studentId}.ics`;
                     document.body.appendChild(link);
                     link.click();
                     document.body.removeChild(link);
                 }
             });
             
             document.getElementById('copyBtn').addEventListener('click', function() {
                 const urlInput = document.getElementById('urlInput');
                 urlInput.select();
                 urlInput.setSelectionRange(0, 99999); // For mobile devices
                 
                 navigator.clipboard.writeText(urlInput.value).then(function() {
                     const successMessage = document.getElementById('successMessage');
                     successMessage.style.display = 'block';
                     setTimeout(function() {
                         successMessage.style.display = 'none';
                     }, 2000);
                 }).catch(function(err) {
                     // Fallback for older browsers
                     document.execCommand('copy');
                     const successMessage = document.getElementById('successMessage');
                     successMessage.style.display = 'block';
                     setTimeout(function() {
                         successMessage.style.display = 'none';
                     }, 2000);
                 });
             });
        </script>
    </body>
    </html>
    ''')

# Generate ICS file route
def get_timetable():
    student_id = request.args.get('student_id')
    student_id = int(student_id)
    
    if not student_id:
        return "Please provide a student ID", 400
    
    # Download timetable HTML
    html_content = download_timetable_html(student_id)
    
    if not html_content:
        return "Failed to download timetable. Please check if the student ID is correct", 500
    
    # Parse timetable information
    timetable_data = parse_timetable_from_html(html_content, student_id)
    
    if not timetable_data:
        return "Failed to parse timetable information", 500
    
    # Generate ICS content
    ics_content = generate_ics_content(timetable_data, student_id)
    
    # Return ICS file
    response = Response(ics_content, mimetype='text/calendar')
    response.headers['Content-Disposition'] = f'attachment; filename="timetable_{student_id}.ics"'
    return response

# Register routes for Flask application
app.add_url_rule('/', 'home', home, methods=['GET'])
app.add_url_rule('/timetable', 'get_timetable', get_timetable, methods=['GET'])

if __name__ == '__main__':
    # In production, should use WSGI servers like Gunicorn or uWSGI
    # This is for development environment only
    # Read environment variables with default values
    host = os.environ.get('APP_HOST', '0.0.0.0')
    port = int(os.environ.get('APP_PORT', '5002'))
    debug = os.environ.get('APP_DEBUG', 'True').lower() in ('true', '1', 't')
    
    app.run(host=host, port=port, debug=debug)