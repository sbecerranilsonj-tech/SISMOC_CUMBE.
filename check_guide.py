from django.test import Client
from django.contrib.auth import get_user_model

u = get_user_model().objects.get(username='contadora.cumbe')
c = Client()
c.force_login(u)
r = c.get('/', HTTP_HOST='127.0.0.1')
html = r.content.decode('utf-8')
print('tourCapa:', 'tourCapa' in html)
print('tourAbrirCentro:', 'tourAbrirCentro' in html)
print('tourAyudaFlotante:', 'tourAyudaFlotante' in html)
import re
m = re.search(r'id="tourAbrirCentro"', html)
print('tourAbrirCentro found:', m is not None)
i = html.find('Onboarding interactivo')
if i >= 0:
    print('Onboarding interactivo found in HTML')
else:
    print('Onboarding interactivo NOT found')
    print('Last 500:', repr(html[-500:]))
