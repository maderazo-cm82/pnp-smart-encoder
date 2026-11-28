import json, sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.workbook.defined_name import DefinedName
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter as L
from datetime import date

SRC = sys.argv[1]
OUT = sys.argv[2]
d = json.load(open(SRC))
lists = d['lists']
addr = d['address']  # provinceCode, province, cityCode, city, barangayCode, barangay

FONT = 'Arial'
f = lambda **k: Font(name=FONT, **k)
HDR_FILL = PatternFill('solid', start_color='1F3864')
REQ_FILL = PatternFill('solid', start_color='FFF2CC')   # required input
OPT_FILL = PatternFill('solid', start_color='FFFFFF')
DEF_FILL = PatternFill('solid', start_color='E2EFDA')   # has default
APP_FILL = PatternFill('solid', start_color='D9D9D9')   # app writes
EX_FILL = PatternFill('solid', start_color='DDEBF7')
thin = Side(style='thin', color='BFBFBF')
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)

wb = Workbook()

# ---------------- Lists sheet ----------------
wl = wb.active
wl.title = 'Lists'
txt = lambda key: [t for _, t in lists[key]]
list_cols = [
    ('Qualifier', txt('qualifier')),
    ('Sex', txt('gender')),
    ('CivilStatus', txt('civilstatus')),
    ('PWDCategory', txt('pwd_category')),
    ('YesNo', ['YES', 'NO']),
    ('Nationality', txt('nationality')),
    ('Birthplace', txt('birthplace')),
    ('Complexion', txt('complexion')),
    ('BloodType', txt('bloodtype')),
    ('Religion', txt('religion')),
    ('Education', txt('educationlevel')),
    ('Occupation', txt('occupation')),
    ('Purpose', txt('purpose')),
    ('PoliceStation', txt('pstation')),
    ('Status', ['Pending', 'Ready', 'Account Created', 'Profile Saved',
                'Appointment Saved', 'Paid', 'Error', 'Skipped']),
]
provinces = []
for r in addr:
    if r[1] not in provinces:
        provinces.append(r[1])
list_cols.append(('Province', provinces))

for ci, (name, vals) in enumerate(list_cols, start=1):
    c = wl.cell(row=1, column=ci, value=name)
    c.font = f(bold=True, color='FFFFFF'); c.fill = HDR_FILL
    for ri, v in enumerate(vals, start=2):
        wl.cell(row=ri, column=ci, value=v).font = f()
    col = L(ci)
    ref = f"Lists!${col}$2:${col}${len(vals)+1}"
    wb.defined_names[f"lst{name}"] = DefinedName(f"lst{name}", attr_text=ref)
    wl.column_dimensions[col].width = min(45, max(12, max(len(str(v)) for v in vals) + 2))
wl.freeze_panes = 'A2'

# ---------------- Cities sheet (Province -> City) ----------------
wc = wb.create_sheet('Cities')
wc.append(['Province', 'City/Municipality', 'ProvinceCode', 'CityCode'])
seen = set()
for r in addr:
    k = (r[1], r[3])
    if k in seen:
        continue
    seen.add(k)
    wc.append([r[1], r[3], r[0], r[2]])
n_city = wc.max_row
for c in wc[1]:
    c.font = f(bold=True, color='FFFFFF'); c.fill = HDR_FILL
for col, w in zip('ABCD', (34, 44, 14, 14)):
    wc.column_dimensions[col].width = w
wc.freeze_panes = 'A2'

# ---------------- Barangays sheet (Province|City -> Barangay) ----------------
wbg = wb.create_sheet('Barangays')
wbg.append(['Key (Province|City)', 'Barangay', 'Province', 'City/Municipality',
            'ProvinceCode', 'CityCode', 'BarangayCode'])
for r in addr:
    if not r[5]:
        continue
    wbg.append([f"{r[1]}|{r[3]}", r[5], r[1], r[3], r[0], r[2], r[4]])
n_brgy = wbg.max_row
for c in wbg[1]:
    c.font = f(bold=True, color='FFFFFF'); c.fill = HDR_FILL
for col, w in zip('ABCDEFG', (50, 36, 30, 36, 14, 14, 14)):
    wbg.column_dimensions[col].width = w
wbg.freeze_panes = 'A2'

# ---------------- Encode sheet ----------------
we = wb.create_sheet('Encode', 0)

# (header, kind, width, list_or_rule, comment)
# kind: req / opt / def / app
COLS = [
    ('No.', 'app', 6, None, 'Numero ng record.'),
    ('Status', 'app', 18, 'lstStatus', 'Pending = bagong record. Ang app ang mag-a-update nito.'),
    ('Email', 'req', 30, 'email', 'Email ng applicant. Ito rin ang User Name sa login. Dapat unique.'),
    ('Password', 'req', 18, 'password', '12-50 characters; may uppercase, lowercase, number at special character. Protektahan ang file na ito.'),
    ('Given Name', 'req', 18, None, 'ALL CAPS. Hindi na mae-edit sa site pagkatapos mag-register.'),
    ('Middle Name', 'opt', 16, None, 'ALL CAPS. Blangko kung wala (huwag N/A).'),
    ('Surname', 'req', 18, None, 'ALL CAPS. Hindi na mae-edit pagkatapos mag-register.'),
    ('Qualifier', 'opt', 10, 'lstQualifier', 'Blangko kung wala.'),
    ('Sex', 'req', 9, 'lstSex', None),
    ('Civil Status', 'req', 16, 'lstCivilStatus', None),
    ('Birth Date', 'req', 13, 'birthdate', 'Petsa (MM/DD/YYYY). Hindi na mae-edit pagkatapos mag-register.'),
    ('Birth Cert Reg #', 'opt', 16, None, 'Max 50 characters.'),
    ('PWD ID Number', 'opt', 16, 'pwdnum', 'Kapag may laman: iche-check ng app ang PWD. Max 15 characters.'),
    ('PWD Category', 'opt', 30, 'lstPWDCategory', 'Required kapag may PWD ID Number.'),
    ('First Time Job Seeker', 'opt', 12, 'lstYesNo', 'YES = one-time FREE clearance (RA 11261). Kailangan ng barangay certification. Blangko = NO.'),
    ('Nationality', 'req', 16, 'lstNationality', None),
    ('Birth Place', 'req', 36, 'lstBirthplace', 'Format: LUNGSOD/BAYAN, PROBINSYA. Piliin ang OTHER COUNTRY kung ipinanganak sa ibang bansa.'),
    ('Birth Place (Other Country)', 'opt', 18, None, 'Punan lang kapag OTHER COUNTRY ang Birth Place.'),
    ('House No/Building/Street', 'req', 28, None, 'Max 100 characters.'),
    ('Province', 'req', 22, 'lstProvince', 'Para sa NCR, piliin ang METRO MANILA.'),
    ('City/Municipality', 'req', 26, 'city', 'Pumili muna ng Province.'),
    ('Barangay', 'req', 26, 'barangay', 'Pumili muna ng City/Municipality.'),
    ('Mobile Number', 'req', 14, 'mobile', '11 digits, nagsisimula sa 09. Halimbawa: 09171234567'),
    ('Telephone', 'opt', 13, None, None),
    ('Height (cm)', 'def', 10, 'height', 'Blangko = 169'),
    ('Weight (kg)', 'def', 10, 'weight', 'Blangko = 60'),
    ('Complexion', 'def', 11, 'lstComplexion', 'Blangko = Fair'),
    ('Identifying Marks', 'opt', 16, None, None),
    ('Blood Type', 'def', 10, 'lstBloodType', 'Blangko = Unknown'),
    ('Religion', 'def', 24, 'lstReligion', 'Blangko = Roman Catholic'),
    ('Educational Attainment', 'def', 26, 'lstEducation', 'Blangko = Senior High School Graduate'),
    ('Occupation', 'def', 20, 'lstOccupation', 'Blangko = Others'),
    ("Father's Given Name", 'opt', 16, None, None),
    ("Father's Middle Name", 'opt', 16, None, None),
    ("Father's Surname", 'opt', 16, None, None),
    ("Father's Qualifier", 'opt', 10, 'lstQualifier', None),
    ("Father's Birth Place", 'opt', 30, 'lstBirthplace', None),
    ("Mother's Given Name", 'opt', 16, None, None),
    ("Mother's Middle Name", 'opt', 16, None, None),
    ("Mother's Surname", 'opt', 16, None, None),
    ("Mother's Qualifier", 'opt', 10, 'lstQualifier', None),
    ("Mother's Birth Place", 'opt', 30, 'lstBirthplace', None),
    ('Spouse Given Name', 'opt', 16, None, None),
    ('Spouse Middle Name', 'opt', 16, None, None),
    ('Spouse Surname', 'opt', 16, None, None),
    ('Spouse Qualifier', 'opt', 10, 'lstQualifier', None),
    ('Purpose', 'req', 18, 'lstPurpose', None),
    ('Police Station', 'req', 30, 'lstPoliceStation', None),
    # app outputs
    ('Appointment Date', 'app', 30, None, 'Pupunuin ng app: pinakamalapit na available na slot.'),
    ('Reference #', 'app', 22, None, 'Pupunuin ng app pagkatapos ng Save Appointment.'),
    ('Amount To Pay', 'app', 12, None, 'Pupunuin ng app.'),
    ('Payment Status', 'app', 14, None, 'PENDING / PAID. Pupunuin ng app mula sa Transaction History.'),
    ('Encoder', 'app', 14, None, 'Pangalan ng duty encoder na nag-approve.'),
    ('Approved At', 'app', 18, None, 'Oras ng huling approval.'),
    ('Remarks / Error', 'app', 30, None, 'Dahilan kapag Error o Skipped.'),
]
idx = {h: i + 1 for i, (h, *_rest) in enumerate(COLS)}
col = {h: L(i) for h, i in idx.items()}

HR = 1
FIRST, LAST = 3, 502   # row 2 = example
for h, kind, w, rule, note in COLS:
    c = we.cell(row=HR, column=idx[h], value=h)
    c.font = f(bold=True, color='FFFFFF')
    c.fill = HDR_FILL
    c.alignment = Alignment(wrap_text=True, vertical='center', horizontal='center')
    c.border = BORDER
    if note:
        c.comment = Comment(note, 'Template')
    we.column_dimensions[col[h]].width = w
we.row_dimensions[HR].height = 42

example = {
    'No.': 0, 'Status': 'HALIMBAWA', 'Email': 'delacruz.jm95@primadz.com', 'Password': 'Sample#Pass2026',
    'Given Name': 'JUAN', 'Middle Name': 'MERCADO', 'Surname': 'DELA CRUZ', 'Qualifier': None,
    'Sex': 'Male', 'Civil Status': 'Single', 'Birth Date': date(1995, 5, 14), 'Birth Cert Reg #': None,
    'PWD ID Number': None, 'PWD Category': None, 'First Time Job Seeker': 'NO', 'Nationality': 'FILIPINO',
    'Birth Place': 'SAN PABLO CITY, LAGUNA', 'House No/Building/Street': '98 SCHETELIG AVE',
    'Province': 'LAGUNA', 'City/Municipality': 'SAN PABLO CITY', 'Barangay': None,
    'Mobile Number': '09171234567', 'Height (cm)': 169, 'Weight (kg)': 60, 'Complexion': 'Fair',
    'Blood Type': 'O+', 'Religion': 'Roman Catholic', 'Educational Attainment': 'Senior High School Graduate',
    'Occupation': 'Others', 'Purpose': 'General', 'Police Station': 'San Pablo City PS, LAGUNA PPO',
}
# pick a real barangay for the example
for r in addr:
    if r[1] == 'LAGUNA' and r[3] == example['City/Municipality'] and r[5]:
        example['Barangay'] = r[5]; break
if not example['Barangay']:
    raise SystemExit('example barangay not found')
assert example['Birth Place'] in txt('birthplace'), 'example birthplace not in list'

CALC_FILL = PatternFill('solid', start_color='FCE4D6')
fills = {'req': REQ_FILL, 'opt': OPT_FILL, 'def': DEF_FILL, 'app': APP_FILL, 'calc': CALC_FILL}
for h, kind, *_ in COLS:
    c = we.cell(row=2, column=idx[h], value=example.get(h))
    c.font = f(italic=True, color='1F4E79'); c.fill = EX_FILL; c.border = BORDER
    for r in range(FIRST, LAST + 1):
        cc = we.cell(row=r, column=idx[h])
        cc.font = f(); cc.fill = fills[kind]; cc.border = BORDER
# formats
for r in range(2, LAST + 1):
    we.cell(row=r, column=idx['Birth Date']).number_format = 'mm/dd/yyyy'
    for h in ('Mobile Number', 'Telephone', 'PWD ID Number', 'Birth Cert Reg #'):
        we.cell(row=r, column=idx[h]).number_format = '@'
for r in range(FIRST, LAST + 1):
    we.cell(row=r, column=idx['No.'], value=f'=IF({col["Email"]}{r}="","",ROW()-{FIRST-1})')
    we.cell(row=r, column=idx['Status'], value='Pending')

# ---------------- Data validation ----------------
def dv_list(formula, h, msg=None):
    dv = DataValidation(type='list', formula1=formula, allow_blank=True)
    dv.error = msg or 'Pumili lang mula sa listahan.'; dv.errorTitle = 'Hindi tugma'
    dv.showErrorMessage = True
    we.add_data_validation(dv)
    dv.add(f"{col[h]}{FIRST}:{col[h]}{LAST}")

def dv_custom(formula, h, msg):
    dv = DataValidation(type='custom', formula1=formula, allow_blank=True)
    dv.error = msg; dv.errorTitle = 'Mali ang format'; dv.showErrorMessage = True
    we.add_data_validation(dv)
    dv.add(f"{col[h]}{FIRST}:{col[h]}{LAST}")

for h, kind, w, rule, note in COLS:
    if rule and rule.startswith('lst'):
        dv_list(rule, h)

r0 = FIRST
P, C = col['Province'], col['City/Municipality']
dv_list(f"OFFSET(Cities!$B$1,MATCH(${P}{r0},Cities!$A:$A,0)-1,0,COUNTIF(Cities!$A:$A,${P}{r0}),1)",
        'City/Municipality', 'Pumili muna ng Province, tapos City/Municipality mula sa listahan.')
dv_list(f"OFFSET(Barangays!$B$1,MATCH(${P}{r0}&\"|\"&${C}{r0},Barangays!$A:$A,0)-1,0,"
        f"COUNTIF(Barangays!$A:$A,${P}{r0}&\"|\"&${C}{r0}),1)",
        'Barangay', 'Pumili muna ng City/Municipality, tapos Barangay mula sa listahan.')
E = col['Email']
dv_custom(f'AND(ISNUMBER(FIND("@",{E}{r0})),COUNTIF(${E}${FIRST}:${E}${LAST},{E}{r0})=1)', 'Email',
          'Dapat may @ at hindi pa nagamit sa ibang row.')
PW = col['Password']
dv_custom(f'AND(LEN({PW}{r0})>=12,LEN({PW}{r0})<=50)', 'Password', '12 hanggang 50 characters.')
dv = DataValidation(type='date', operator='between', formula1='DATE(1900,1,1)', formula2='TODAY()', allow_blank=True)
dv.error = 'Ilagay ang petsa (MM/DD/YYYY), hindi lampas ngayong araw.'; dv.showErrorMessage = True
we.add_data_validation(dv); dv.add(f"{col['Birth Date']}{FIRST}:{col['Birth Date']}{LAST}")
M = col['Mobile Number']
dv_custom(f'AND(LEN({M}{r0})=11,LEFT({M}{r0},2)="09",ISNUMBER(--{M}{r0}))', 'Mobile Number',
          '11 digits na nagsisimula sa 09, hal. 09171234567')
dv_custom(f'LEN({col["PWD ID Number"]}{r0})<=15', 'PWD ID Number', 'Max 15 characters.')
for h, lo, hi in (('Height (cm)', 50, 250), ('Weight (kg)', 20, 300)):
    dv = DataValidation(type='decimal', operator='between', formula1=str(lo), formula2=str(hi), allow_blank=True)
    dv.error = f'Numero lang ({lo}-{hi}).'; dv.showErrorMessage = True
    we.add_data_validation(dv); dv.add(f"{col[h]}{FIRST}:{col[h]}{LAST}")

we.freeze_panes = we.cell(row=FIRST - 1, column=idx['Given Name'])
we.freeze_panes = 'E3'
we.auto_filter.ref = f"A{HR}:{L(len(COLS))}{LAST}"

# ---------------- Paano Gamitin (legend) ----------------
wg = wb.create_sheet('Paano Gamitin', 0)
rows = [
    ('PNP Clearance Encoding Template', 'title'),
    (f"Mga listahan galing sa pnpclearance.ph, kinopya noong {d['copied_at'][:10]}: "
     f"{len(provinces)} probinsya, {n_city-1:,} lungsod/bayan, {n_brgy-1:,} barangay.", 'note'),
    ('', None),
    ('KULAY NG CELL', 'h'),
    ('Dilaw', 'req', 'Required. Dapat may laman bago i-approve.'),
    ('Puti', 'opt', 'Optional.'),
    ('Berde', 'def', 'May default kapag blangko: Height 169, Weight 60, Complexion Fair, Educational Attainment Senior High School Graduate, Occupation Others, Religion Roman Catholic, Blood Type Unknown.'),
    ('Abo', 'app', 'Pupunuin ng app (Status, Reference #, Appointment Date, atbp.). Huwag i-edit.'),
    ('Asul (row 2)', 'ex', 'HALIMBAWA lang. Hindi ito ie-encode ng app.'),
    ('', None),
    ('MGA PATAKARAN', 'h'),
    ('1', None, 'Mag-encode simula row 3 ng sheet na "Encode". ALL CAPS ang mga pangalan.'),
    ('2', None, 'Province, tapos City/Municipality, tapos Barangay: pumili sa pagkakasunod. Kapag pinalitan ang Province, palitan din ang City at Barangay.'),
    ('3', None, 'PWD ID Number: kapag may laman, iche-check ng app ang PWD. Kailangan din ang PWD Category.'),
    ('4', None, 'Given/Middle/Surname at Birth Date ay HINDI na mae-edit sa site pagkatapos mag-register. I-double check bago i-approve.'),
    ('5', None, 'Appointment: kukunin ng app ang pinakamalapit na available na slot simula ngayong araw, na hindi pa lumilipas ang oras (AM 8:00-12:00, PM 1:00-5:00).'),
    ('6', None, 'Ang pagbabayad (LandBank o GCash) ay gagawin ng tao, hindi ng app.'),
    ('7', None, 'Huwag i-enable ang 2FA sa mga account. Pipindutin ng app ang "Remind Me Later".'),
    ('8', None, 'May Password column ang file na ito: itago at huwag i-share sa hindi awtorisado.'),
    ('', None),
    ('MGA APPROVAL NG DUTY ENCODER', 'h'),
    ('#1', None, 'Registration: Review Your Information, tapos Confirm & Create Account'),
    ('#2', None, 'Registration: Confirm Account Creation, tapos Yes, Create Account'),
    ('#3', None, 'Profile: Save Profile'),
    ('#4', None, 'Appointment: Save Appointment, tapos Save sa "Are you sure?"'),
]
fillmap = {'calc': CALC_FILL, 'req': REQ_FILL, 'opt': OPT_FILL, 'def': DEF_FILL, 'app': APP_FILL, 'ex': EX_FILL}
for i, row in enumerate(rows, start=1):
    a = wg.cell(row=i, column=1, value=row[0])
    kind = row[1]
    if kind == 'title':
        a.font = f(bold=True, size=16, color='1F3864')
    elif kind == 'h':
        a.font = f(bold=True, size=12, color='1F3864')
    elif kind == 'note':
        a.font = f(italic=True, color='595959')
    else:
        a.font = f(bold=True)
    if kind in fillmap:
        a.fill = fillmap[kind]; a.border = BORDER
    if len(row) > 2:
        b = wg.cell(row=i, column=2, value=row[2]); b.font = f()
        b.alignment = Alignment(wrap_text=True, vertical='top')
wg.column_dimensions['A'].width = 16
wg.column_dimensions['B'].width = 110

wb.active = wb.sheetnames.index('Encode')
for ws in (wl, wc, wbg):
    ws.sheet_properties.tabColor = '808080'
wb.save(OUT)
print('saved', OUT, 'cities', n_city - 1, 'brgy', n_brgy - 1, 'example brgy', example['Barangay'])
