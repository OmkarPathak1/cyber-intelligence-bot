import getpass,json,urllib.request
secret=getpass.getpass('Bot token: ')
try:
    with urllib.request.urlopen('https://api.telegram.org/bot'+secret+'/getUpdates',timeout=20) as r:
        for u in json.load(r)['result']:
            if 'message' in u and u['message']['chat']['type']=='private': print('OWNER_ID:',u['message']['from']['id'])
            if 'channel_post' in u: print('CHANNEL_ID:',u['channel_post']['chat']['id'])
except Exception: print('Request failed; verify token and network.')
