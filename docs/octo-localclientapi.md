# octo指纹浏览器本地客户端接口文档
GET
List Active Profiles
http://localhost:58888/api/profiles/active
Shows the list of profiles launched on your device. webSocketDebuggerUrl will be shown only for profiles that are launched in the headless mode.

POST
Start Profile
http://localhost:58888/api/profiles/start
debug_port=true enables the automation port. A random free port will be selected.

debug_port=20000 launches the browser on a specific port. Allowed values: 1024-65534.

timeout - seconds overrides the default start timeout value. This is usually required if you are using slow proxies.

flags - list[string] allows you to add additional Chromium flags. Note: we recommend against adding any flags and we don't guarantee correct browser work if you decide to do so. Use this only if you are certain that you absolutely need this and you know precisely what you are doing.

profile_data - mapping allows to override some profile fields during start (images_load_limit: null, size in bytes)

--disk-cache-dir allows you to change the default cache folder. If you want to save your cached data (images, scripts, etc.), you can add this flag and add a path to the desired folder. The path should be outside the profile folder. By default the cache is cleared every time you close the profile.
example: flags:["--disk-cache-dir=C:/Cache"]

--disable-backgrounding-occluded-windows can be useful if you automate many profiles at the same time and your scripts do not work correctly in windows that are out of focus (running in the background).

To listen to, e.g., 0.0.0.0 interface you can add "flags": ["--remote-debugging-address=0.0.0.0"]

chromedrivers allows you to download official chromedrivers.

Plain Text
START_ERROR_CODES = {
    ComponentNotFoundException: 1,
    ProfileAlreadyRunningException: 2,
    ProfileStartFailedException: 3,
    GetProxyDataFailedException: 4,
    InvalidProxyDataException: 5,
    ProfileNotFoundException: 6,
    NoSubscriptionException: 7,
    OutdatedVersionException: 8,
    ProfileVersionConsistencyError: 9,
}
HEADERS
Content-Type
application/json

Body
raw (json)
json
{
    "uuid": "",
    "headless": false,
    "debug_port": true,
    "only_local": true,
    "flags": [],
    "timeout": 120,
    "password": "password" // [optional]
}


POST
Stop Profile
http://localhost:58888/api/profiles/stop
HEADERS
Content-Type
application/json

Body
raw (json)
json
{
    "uuid": ""
}


POST
Force Stop Profile
http://localhost:58888/api/profiles/force_stop
Requires Octo Browser 1.7 or later

HEADERS
Content-Type
application/json

Body
raw (json)
json
{
    "uuid": ""
}

POST
Login
http://localhost:58888/api/auth/login
Requires Octo Browser 1.8.0 or later

HEADERS
Content-Type
application/json

Body
raw (json)
json
{
    "email": "useremail@domain.net",
    "password": "userpassword"
}


POST
Logout
http://localhost:58888/api/auth/logout
Requires Octo Browser 1.8.0 or later


GET
Get Client Version
http://localhost:58888/api/update
Shows the current and latest available browser versions. Update_required field indicates a critical update availability. A critical update means that the current browser version is no longer supported and an update is strongly recommended.


POST
Update Client
http://localhost:58888/api/update
Triggers an update to the latest available version. If the browser is up to date this will return an error.



GET
Username
http://localhost:58888/api/username
Returns the current user username.


POST
One-time profile
http://localhost:58888/api/profiles/one_time/start
Note: if you don't specify a given parameter, we will generate the best values for it on our servers. Change only the parameters you need to customize.

HEADERS
Content-Type
application/json

Body
raw (json)

{
    "profile_data": {
        "fingerprint": {
            "os": "win",
            "os_version": "11", // [optional]
            "os_arch": "x86", // [optional]
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36", // [optional]
            "screen": "1920x1080", // [optional]
            "languages": { // [optional]
                "type": "ip"
            },
            "timezone": { // [optional]
                "type": "ip"
            },
            "geolocation": { // [optional]
                "type": "ip"
            },
            "cpu": 4, // [optional]
            "ram": 8, // [optional]
            "noise": { // [optional]
                "webgl": true,
                "canvas": false,
                "audio": true,
                "client_rects": false
            },
            "webrtc": { // [optional]
                "type": "ip"
            },
            "dns": "1.1.1.1", // [optional]
            "media_devices": { // [optional]
                "video_in": 1,
                "audio_in": 1,
                "audio_out": 1
            }
        },
        "extensions": [ // [optional]
            "ewbjmajocgfcbeboaewbfgobmjsjcoja@1.0"
        ],
        "start_pages": [ // [optional]
            "https://fb.com"
        ],
        "proxy": { // [optional]
            "type": "socks5",
            "host": "1.1.1.1",
            "port": 5555,
            "login": "",
            "password": ""
        },
        "local_cache": true, // [optional]
        "cookies": [ // [optional]
            {
                "domain": ".google.com",
                "expirationDate": 1639134293.313654,
                "hostOnly": false,
                "httpOnly": false,
                "name": "1P_JAR",
                "path": "/",
                "sameSite": "no_restriction",
                "secure": true,
                "value": "2021-11-10-11"
            }
        ]
    },
    "headless": false, // [optional]
    "debug_port": true, // [optional]
    "flags": [], // [optional]
    "timeout": 60 // [optional]
}


POST
Set profile password
http://localhost:58888/api/profiles/password
Sets password of profile
Minimal length - at least 4 characters

HEADERS
Content-Type
application/json

Body
raw (json)
json
{
    "uuid": "9585dc0cdc1e497896afe81ba1fbcdb6",
    "password": "password"
}

DELETE
Delete profile password
http://localhost:58888/api/profiles/password
Unsets password of profile

HEADERS
Content-Type
application/json

PARAMS
Body
raw (json)
json
{
    "uuid": "9585dc0cdc1e497896afe81ba1fbcdb6",
    "password": "password"
}