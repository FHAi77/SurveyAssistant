# AdsPower API 附录参考

> 来源：AdsPower 原始 API 文档（Postman Collection）

## 参数对象

### user_proxy_config

user_proxy_config对象是环境代理配置的参数信息，AdsPower支持市面上常用的代理软件和协议。

属性名称
类型
必需
默认值
示例
说明

proxy_soft
string
是
-
brightdata
目前支持的代理有brightdata，brightauto，oxylabsauto，ipfoxyauto，kookauto，lumiproxyauto，ssh，other，no_proxy。

proxy_type
string
否
-
socks5
代理的类型，目前支持的类型有http，https，socks5；no_proxy可不传。

proxy_host
string
否
-
pr.oxylabs.io
代理服务器的地址，可以填域名或者IP；no_proxy可不传。

proxy_port
string
否
-
123
代理服务器的端口号；no_proxy可不传。

proxy_user
string
否
-
abc
代理需要登录时的账号。

proxy_password
string
否
-
xyz
代理需要登录时的密码。

proxy_url
string
否
-
http://www.xxx.com/
该URL用于移动代理，仅支持http/https/socks5的代理。  
1、通过该链接，您可以通过手动操作去改变代理的IP地址。  
2、多个环境使用同个代理账号时，刷新IP会改变同个代理账号的IP地址。

global_config
string
否
0
1
使用代理管理的账号列表信息

user_proxy_config需要传入对应的JSON对象，示例：

代理商
JSON
说明

brightdata
{"proxy_soft":"brightdata","proxy_type":"http","proxy_host":"xxxx",  
"proxy_port":"xx","proxy_user":"xxx","proxy_password":"**"}
proxy_type支持设置使用http、https、socks5

brightauto
{"proxy_soft":"brightauto","proxy_type":"http","proxy_host":"xxxx",  
"proxy_port":"xx","proxy_user":"xxx","proxy_password":"**"}
-

oxylabsauto
{"proxy_soft":"oxylabsauto","proxy_type":"http","proxy_host":"xxxx",  
"proxy_port":"xx","proxy_user":"xx","proxy_password":"**"}
-

ipfoxyauto
{"proxy_soft":"ipfoxyauto","proxy_type":"http","proxy_host":"xxxx",  
"proxy_port":"xx","proxy_user":"xx","proxy_password":"**"}
proxy_type支持设置使用http、socks5

kookauto
{"proxy_soft":"kookauto","proxy_type":"http","proxy_host":"xxxx",  
"proxy_port":"xx","proxy_user":"xx","proxy_password":"**"}
proxy_type支持设置使用http、socks5

lumiproxyauto
{"proxy_soft":"lumiproxyauto","proxy_type":"http","proxy_host":"xxxx",  
"proxy_port":"xx","proxy_user":"xx","proxy_password":"**"}
proxy_type支持设置使用http、socks5

other
{"proxy_soft":"other","proxy_type":"socks5","proxy_host":"xxxx",  
"proxy_port":"xx","proxy_user":"xxx","proxy_password":"**"}
proxy_type支持设置使用http、https、socks5

no_proxy
{"proxy_soft":"no_proxy"}
-


### fingerprint_config

fingerprint_config对象是浏览器指纹配置的参数信息，支持多种浏览器指纹配置是AdsPower的产品特性之一。

属性名称
类型
必需
默认值
示例
说明
备注

automatic_timezone
string
否
1
1
1：基于IP自动生成对应的时区(默认)；  
0：指定时区。

timezone
string
否
-
America/Yellowknife
指定时区，默认空字符串""代表本地时区。

webrtc
string
否
disabled
disabled
Chrome即时通信组件，支持：  
forward 转发，使用代理IP覆盖真实IP，代理场景使用，更安全（需升级到V2.6.8.6及以上版本 ）；  
proxy 替换 ，使用代理IP覆盖真实IP，代理场景使用  
local 真实 ，网站会获取真实IP；  
disabled 禁用(默认)，网站会拿不到IP；  
disableUDP 禁用UDP，禁用非代理的UDP流量（仅支持Chrome内核）。

location
string
否
ask
ask
网站请求获取您当前地理位置时的选择，支持：  
询问ask(默认)，与普通浏览器的提示一样；  
允许allow，始终允许网站获取位置；  
禁止block，始终禁止网站获取位置。

location_switch
string
否
1
1
1：基于IP自动生成对应的位置(默认)；  
0：指定位置。

longitude
string
否
-
-40.123321
指定位置的经度，指定位置时必填，范围是-180到180，支持小数点后六位。

latitude
string
否
-
30.123321
指定位置的纬度，指定位置时必填，范围是-90到90，支持小数点后六位。

accuracy
string
否
1000
1000
指定位置的精度(米) ，指定位置时必填，范围10-5000，整数。

language
array
否
["en-US","en"]
["en-US","en","zh-CN","zh"]
浏览器的语言(默认["en-US","en"])，支持传多个语言，格式为字符串数组。

language_switch
string
否
1
1
基于IP国家设置语言：  
0：关闭；  
1：启用。
需升级到V2.4.4.3及以上版本。

page_language_switch
string
否
1
1
基于[语言]匹配界面语言，  
0：关闭；  
1：启用。
使用条件： 1. 需要升级至 “Patch 2.6.7.2” 及以上；  
2. 支持的 SunBrowser 版本：  
a. Windows: Chrome 109 及以上的版本。  
b. macOS：Chrome 119 以上的版本。

page_language
string
否
native
en-US
page_language_switch需为0才生效，page_language默认为native，即本地语言，也可传入国家code，具体查看界面语言

ua
string
否
-
Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/81.0.4044.113 Safari/537.36
user-agent用户信息，默认不传使用随机ua库， 自定义需要确保ua格式与内容符合标准。

screen_resolution
string
否
none
1024_600
屏幕分辨率，none: 使用电脑当前分辨率; random: 随机分辨率; 自定义需要下划线分隔，宽_高。

fonts
array
否
-
["all"]  
["Arial","Calibri","Cambria"]
浏览器的字体(默认所有)  
自定义支持多字体英文，格式为字符串数组。

canvas
string
否
1
1
浏览器canvas指纹开关  
1：添加噪音(默认)；  
0：电脑默认。

webgl_image
string
否
1
1
浏览器webgl图像指纹开关  
1：添加噪音(默认)；  
0：电脑默认。

webgl
string
否
3
3
浏览器webgl元数据指纹开关  
0：电脑默认；  
2：自定义（需定义webgl_config）；  
3：随机匹配(该类型仅在新建浏览器接口支持，更新环境信息接口暂不支持)。
自定义，需升级到V2.4.3.9及以上版本。

webgl_config
Object
否
{"unmasked_vendor": "", "unmasked_renderer": "", "webgpu": { "webgpu_switch": "1" }}
{"unmasked_vendor": "Google Inc.", "unmasked_renderer": "ANGLE (Intel(R) HD Graphics 620 Direct3D11 vs_5_0 ps_5_0)", "webgpu": { "webgpu_switch": "1" }}
浏览器webgl元数据自定义，unmasked_vendor：厂商，unmasked_renderer：渲染。  
该值只有在webgl为2时才会启动自定义。  
当webgl为2时，厂商和渲染均不能为空，否则采用电脑默认。  
webgpu基于webgl_config:  
1：基于 WebGL 匹配；  
2：真实；  
0：禁用。
需升级到V2.6.8.1及以上版本。

audio
string
否
1
1
音频指纹开关：  
1：添加噪音(默认)；  
0：电脑默认。

do_not_track
string
否
default
true
DNT即"do not track"，“请勿跟踪”浏览器设置开关，支持：  
default(默认)；  
true：开启；  
false：关闭。

hardware_concurrency
string
否
4
4
电脑CPU核数，支持：  
default(电脑实际CPU核数)，2，4(不传默认4核)，6，8，16。

device_memory
string
否
8
8
电脑内存大小，支持：  
default(电脑实际内存大小)， 2，4，6，8(不传默认8G)。

flash
string
否
block
allow
flash配置开关，支持：  
allow：启用；  
block：关闭(默认)。

scan_port_type
string
否
1
1
端口扫描保护，支持：  
1：启用(默认)；  
0：关闭。

allow_scan_ports
array
否
-
["4000","4001"]
端口扫描保护启用时允许被扫描的指定端口，格式为字符串数组，默认不传为空。

media_devices
string
否
1
1
媒体设备开关：  
0：关闭（每个  
浏览器使用当前电脑默认的媒体设备id）；  
1: 噪音（设备数量跟随本机）；  
2：噪音（自定义设备数量，需传 media_devices_num）。
需升级到V2.6.4.2及以上版本 。

media_devices_num
string
否
{"audioinput_num": "1", "videoinput_num": "1", "audiooutput_num": "1"}
{"audioinput_num": "1", "videoinput_num": "2", "audiooutput_num": "3"}
audioinput_num： 麦克风数量(1-9)；  
videoinput_num：摄像机数量(1-9)；  
audiooutput_num: 扬声器数量(1-9)
需升级到V2.6.4.2及以上版本。

client_rects
string
否
1
1
ClientRects指纹：  
0：每个浏览器使用当前电脑默认的ClientRects；  
1：添加相应的噪音，同一电脑上为每个浏览器生成不同的ClientRects。
需升级到V3.6.2及以上版本。

device_name_switch
string
否
1
1
设备名称：  
0：关闭, 每个浏览器使用当前电脑的设备名称；  
1：掩盖, 使用合适的值代替您真实的设备名称；  
2：自定义设备名称。
需升级到3.6.25及以上版本，值为2时需升级到V2.4.8.1及以上版本。

device_name
string
否
-
abcd
自定义设备名称。
需升级到V2.4.8.1及以上版本。

random_ua
Object
否
-
{"ua_browser":["chrome"],"ua_version":["80"],"ua_system_version":["Windows 10"]}
支持指定类型、系统、版本设置ua。若同时传入了自定义ua，则优先使用自定义的ua。  
ua_browser: 类型，chrome

speech_switch
string
否
1
1
SpeechVoices指纹：  
0：每个浏览器使用当前电脑默认的SpeechVoices；  
1：添加相应的噪音，同一电脑上为每个浏览器生成不同的SpeechVoices。
软件版本需升级到V3.11.10及以上版本,内核版本需升级到V2.5.0.9及以上版本。

mac_address_config
Object
否
{"model": "1", "address": ""}
{"model": "2", "address": "E4-02-9B-3B-E9-27"}
MAC地址：支持设置合适的值代替真是的MAC地址。  
  
model: 0 （使用当前电脑的MAC地址），1（匹配合适的值代替真实的MAC地址）， 2（自定义合适的值代替真实的MAC地址） 。  
  
address: 自定义MAC地址，当model为2时，需传入该值。
软件版本需升级到V4.3.9及以上版本。

browser_kernel_config
Object
否
{"version": "ua_auto", "type":"chrome"}
{"version": "99", "type":"chrome"}
使用对应浏览器内核打开浏览器。  
  
version:内核版本，参数说明："92"为92版内核、"99"为99版内核；"ua_auto"为智能匹配；  
  
type：浏览器类型，chrome

gpu
string
否
0
0
0：使用【本地设置-硬件加速】的配置；  
1：开启硬件加速，可提升浏览器性能。使用不同的硬件，可能会影响硬件相关的指纹；  
2：关闭硬件加速，会降低浏览器性能。

tls_switch
string
否
'0'
'1'
‘1’ 为开启禁用， ‘0’ 为不禁用

tls
string
tls_switch 参数为 '1' 时，必填。
''
'0xC02C,0xC030'
传入对应的 tls 16进制码，多个用英文逗号分隔，详情见 chrome_tls_cripher

gyroscope
string
否
1
1
0：关闭  
1：开启
需升级至Patch 2.8.5.9及以上版本。

ua_version: list，非必填，支持当前主流版本，不填默认在所有版本中随机。

ua_system_version: list，非必填，不填默认在所有系统中随机，支持 ：

- Android（*指定版本：Android 9、Android 10、Android 11、Android 12、Android 13）

- iOS（*指定版本：iOS 14、iOS 15）

- Windows（*指定版本：Windows 7、Windows 8、Windows 10、Windows 11）

- Mac OS X（*指定版本：Mac OS X 10、Mac OS X 11、Mac OS X 12、Mac OS X 13）

- Linux

{
    TLS_ECDHE_ECDSA_WITH_AES_256_GCM_SHA384: '0xC02C',
    TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384: '0xC030',
    TLS_ECDHE_ECDSA_WITH_AES_128_GCM_SHA256: '0xC02B',
    TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256: '0xC02F',
    TLS_ECDHE_ECDSA_WITH_CHACHA20_POLY1305_SHA256: '0xCCA9',
    TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256: '0xCCA8',
    TLS_DHE_RSA_WITH_AES_256_GCM_SHA384: '0x009F',
    TLS_DHE_RSA_WITH_AES_128_GCM_SHA256: '0x009E',
    TLS_ECDHE_ECDSA_WITH_AES_256_CBC_SHA384: '0xC024',
    TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA384: '0xC028',
    TLS_ECDHE_ECDSA_WITH_AES_256_CBC_SHA: '0xC00A',
    TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA: '0xC014',
    TLS_DHE_RSA_WITH_AES_256_CBC_SHA256: '0x006B',
    TLS_DHE_RSA_WITH_AES_256_CBC_SHA: '0x0039',
    TLS_ECDHE_ECDSA_WITH_AES_128_CBC_SHA256: '0xC023',
    TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA256: '0xC027',
    TLS_ECDHE_ECDSA_WITH_AES_128_CBC_SHA: '0xC009',
    TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA: '0xC013',
    TLS_DHE_RSA_WITH_AES_128_CBC_SHA256: '0x0067',
    TLS_DHE_RSA_WITH_AES_128_CBC_SHA: '0x0033',
    TLS_RSA_WITH_AES_256_GCM_SHA384: '0x009D',
    TLS_RSA_WITH_AES_128_GCM_SHA256: '0x009C',
    TLS_RSA_WITH_AES_256_CBC_SHA256: '0x003D',
    TLS_RSA_WITH_AES_128_CBC_SHA256: '0x003C',
    TLS_RSA_WITH_AES_256_CBC_SHA: '0x0035',
    TLS_RSA_WITH_AES_128_CBC_SHA: '0x002F',
    TLS_AES_128_CCM_8_SHA256: '0x1305',
    TLS_AES_128_CCM_SHA256: '0x1304',
}

fingerprint_config需要传入对应的JSON对象，不能为{}，示例:

{
"automatic_timezone": "1",
"language": ["en-US","en","zh-CN","zh"],
"ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.141",
"flash": "block",
"webrtc": "disabled"
}


---


## 国家码

国家码Country code列表：注意传参时填前面的缩写，如cn: 'China'传参时填cn

 ad: 'Andorra'
 ae: 'United Arab Emirates'
 af: 'Afghanistan'
 ag: 'Antigua & Barbuda'
 ai: 'Anguilla'
 al: 'Albania'
 am: 'Armenia'
 ao: 'Angola'
 aq: 'Antarctica'
 ar: 'Argentina'
 as: 'American Samoa'
 at: 'Austria'
 au: 'Australia'
 aw: 'Aruba'
 ax: '_land Islands'
 az: 'Azerbaijan'
 ba: 'Bosnia & Herzegovina'
 bb: 'Barbados'
 bd: 'Bangladesh'
 be: 'Belgium'
 bf: 'Burkina'
 bg: 'Bulgaria'
 bh: 'Bahrain'
 bi: 'Burundi'
 bj: 'Benin'
 bl: 'Saint Barthélemy'
 bm: 'Bermuda'
 bn: 'Brunei'
 bo: 'Bolivia'
 bq: 'Caribbean Netherlands'
 br: 'Brazil'
 bs: 'The Bahamas'
 bt: 'Bhutan'
 bv: 'Bouvet Island'
 bw: 'Botswana'
 by: 'Belarus'
 bz: 'Belize'
 ca: 'Canada'
 cc: 'Cocos (Keeling) Islands'
 cf: 'Central African Republic'
 ch: 'Switzerland'
 cl: 'Chile'
 cm: 'Cameroon'
 co: 'Colombia'
 cr: 'Costa Rica'
 cu: 'Cuba'
 cv: 'Cape Verde'
 cx: 'Christmas Island'
 cy: 'Cyprus'
 cz: 'Czech Republic'
 de: 'Germany'
 dj: 'Djibouti'
 dk: 'Denmark'
 dm: 'Dominica'
 do: 'Dominican Republic'
 dz: 'Algeria'
 ec: 'Ecuador'
 ee: 'Estonia'
 eg: 'Egypt'
 eh: 'Western Sahara'
 er: 'Eritrea'
 es: 'Spain'
 fi: 'Finland'
 fj: 'Fiji'
 fk: 'Falkland Islands'
 fm: 'Federated States of Micronesia'
 fo: 'Faroe Islands'
 fr: 'France'
 ga: 'Gabon'
 gd: 'Grenada'
 ge: 'Georgia'
 gf: 'French Guiana'
 gh: 'Ghana'
 gi: 'Gibraltar'
 gl: 'Greenland'
 gn: 'Guinea'
 gp: 'Guadeloupe'
 gq: 'Equatorial Guinea'
 gr: 'Greece'
 gs: 'South Georgia and the South Sandwich Islands'
 gt: 'Guatemala'
 gu: 'Guam'
 gw: 'Guinea-Bissau'
 gy: 'Guyana'
 hk: 'China Hong Kong'
 hm: 'Heard Island and McDonald Islands'
 hn: 'Honduras'
 hr: 'Croatia'
 ht: 'Haiti'
 hu: 'Hungary'
 id: 'Indonesia'
 ie: 'Ireland'
 il: 'Israel'
 im: 'Isle of Man'
 in: 'India'
 io: 'British Indian Ocean Territory'
 iq: 'Iraq'
 ir: 'Iran'
 is: 'Iceland'
 it: 'Italy'
 je: 'Jersey'
 jm: 'Jamaica'
 jo: 'Jordan'
 jp: 'Japan'
 kh: 'Cambodia'
 ki: 'Kiribati'
 km: 'The Comoros'
 kw: 'Kuwait'
 ky: 'Cayman Islands'
 lb: 'Lebanon'
 li: 'Liechtenstein'
 lk: 'Sri Lanka'
 lr: 'Liberia'
 ls: 'Lesotho'
 lt: 'Lithuania'
 lu: 'Luxembourg'
 lv: 'Latvia'
 ly: 'Libya'
 ma: 'Morocco'
 mc: 'Monaco'
 md: 'Moldova'
 me: 'Montenegro'
 mf: 'Saint Martin (France)'
 mg: 'Madagascar'
 mh: 'Marshall islands'
 mk: 'Republic of Macedonia (FYROM)'
 ml: 'Mali'
 mm: 'Myanmar (Burma)'
 mo: 'China Macao'
 mq: 'Martinique'
 mr: 'Mauritania'
 ms: 'Montserrat'
 mt: 'Malta'
 mv: 'Maldives'
 mw: 'Malawi'
 mx: 'Mexico'
 my: 'Malaysia'
 na: 'Namibia'
 ne: 'Niger'
 nf: 'Norfolk Island'
 ng: 'Nigeria'
 ni: 'Nicaragua'
 nl: 'Netherlands'
 no: 'Norway'
 np: 'Nepal'
 nr: 'Nauru'
 om: 'Oman'
 pa: 'Panama'
 pe: 'Peru'
 pf: 'French polynesia'
 pg: 'Papua New Guinea'
 ph: 'The Philippines'
 pk: 'Pakistan'
 pl: 'Poland'
 pn: 'Pitcairn Islands'
 pr: 'Puerto Rico'
 ps: 'Palestinian territories'
 pw: 'Palau'
 py: 'Paraguay'
 qa: 'Qatar'
 re: 'Réunion'
 ro: 'Romania'
 rs: 'Serbia'
 ru: 'Russian Federation'
 rw: 'Rwanda'
 sb: 'Solomon Islands'
 sc: 'Seychelles'
 sd: 'Sudan'
 se: 'Sweden'
 sg: 'Singapore'
 si: 'Slovenia'
 sj: 'Template:Country data SJM Svalbard'
 sk: 'Slovakia'
 sl: 'Sierra Leone'
 sm: 'San Marino'
 sn: 'Senegal'
 so: 'Somalia'
 sr: 'Suriname'
 ss: 'South Sudan'
 st: 'Sao Tome & Principe'
 sv: 'El Salvador'
 sy: 'Syria'
 sz: 'Swaziland'
 tc: 'Turks & Caicos Islands'
 td: 'Chad'
 tg: 'Togo'
 th: 'Thailand'
 tk: 'Tokelau'
 tl: 'Timor-Leste (East Timor)'
 tn: 'Tunisia'
 to: 'Tonga'
 tr: 'Turkey'
 tv: 'Tuvalu'
 tz: 'Tanzania'
 ua: 'Ukraine'
 ug: 'Uganda'
 us: 'United States of America (USA)'
 uy: 'Uruguay'
 va: 'Vatican City (The Holy See)'
 ve: 'Venezuela'
 vg: 'British Virgin Islands'
 vi: 'United States Virgin Islands'
 vn: 'Vietnam'
 wf: 'Wallis and Futuna'
 ws: 'Samoa'
 ye: 'Yemen'
 yt: 'Mayotte'
 za: 'South Africa'
 zm: 'Zambia'
 zw: 'Zimbabwe'
 cn: 'China'
 cg: 'Republic of the Congo'
 cd: 'Democratic Republic of the Congo'
 mz: 'Mozambique'
 gg: 'Guernsey'
 gm: 'Gambia'
 mp: 'Northern Mariana Islands'
 et: 'Ethiopia'
 nc: 'New Caledonia'
 vu: 'Vanuatu'
 tf: 'French Southern Territories'
 nu: 'Niue'
 um: 'United States Minor Outlying Islands'
 ck: 'Cook Islands'
 gb: 'Great Britain'
 tt: 'Trinidad & Tobago'
 vc: 'St. Vincent & the Grenadines'
 tw: 'China Taiwan'
 nz: 'New Zealand'
 sa: 'Saudi Arabia'
 la: 'Laos'
 kp: 'North Korea'
 kr: 'South Korea'
 pt: 'Portugal'
 kg: 'Kyrgyzstan'
 kz: 'Kazakhstan'
 tj: 'Tajikistan'
 tm: 'Turkmenistan'
 uz: 'Uzbekistan'
 kn: 'St. Kitts & Nevis'
 pm: 'Saint-Pierre and Miquelon'
 sh: 'St. Helena & Dependencies'
 lc: 'St. Lucia'
 mu: 'Mauritius'
 ci: 'C_te d\'Ivoire'
 ke: 'Kenya'
 mn: 'Mongolia'

---


## 时区

时区timezone列表：注意传参时填GMT的内容，如tz:`GMT+08:00`,gmt:`Asia/Shanghai`

 tz: 'GMT-09:00', gmt: 'America/Metlakatla'  
 tz: 'GMT-12:00', gmt: 'Etc/GMT+12'  
 tz: 'GMT-11:00', gmt: 'Etc/GMT+11'  
 tz: 'GMT-11:00', gmt: 'Pacific/Midway'  
 tz: 'GMT-11:00', gmt: 'Pacific/Niue'  
 tz: 'GMT-11:00', gmt: 'Pacific/Pago Pago'  
 tz: 'GMT-10:00', gmt: 'America/Adak'  
 tz: 'GMT-10:00', gmt: 'Etc/GMT+10'  
 tz: 'GMT-10:00', gmt: 'HST'  
 tz: 'GMT-10:00', gmt: 'Pacific/Honolulu'  
 tz: 'GMT-10:00', gmt: 'Pacific/Rarotonga'  
 tz: 'GMT-10:00', gmt: 'Pacific/Tahiti'  
 tz: 'GMT-09:30', gmt: 'Pacific/Marquesas'  
 tz: 'GMT-09:00', gmt: 'America/Anchorage'  
 tz: 'GMT-09:00', gmt: 'America/Juneau'  
 tz: 'GMT-09:00', gmt: 'America/Nome'  
 tz: 'GMT-09:00', gmt: 'America/Sitka'  
 tz: 'GMT-09:00', gmt: 'America/Yakutat'  
 tz: 'GMT-09:00', gmt: 'Etc/GMT+9'  
 tz: 'GMT-09:00', gmt: 'Pacific/Gambier'  
 tz: 'GMT-08:00', gmt: 'America/Los Angeles'  
 tz: 'GMT-08:00', gmt: 'America/Tijuana'  
 tz: 'GMT-08:00', gmt: 'America/Vancouver'  
 tz: 'GMT-08:00', gmt: 'Etc/GMT+8'  
 tz: 'GMT-08:00', gmt: 'PST8PDT'  
 tz: 'GMT-08:00', gmt: 'Pacific/Pitcairn'  
 tz: 'GMT-07:00', gmt: 'America/Boise'  
 tz: 'GMT-07:00', gmt: 'America/Cambridge Bay'  
 tz: 'GMT-07:00', gmt: 'America/Chihuahua'  
 tz: 'GMT-07:00', gmt: 'America/Creston'  
 tz: 'GMT-07:00', gmt: 'America/Dawson'  
 tz: 'GMT-07:00', gmt: 'America/Dawson Creek'  
 tz: 'GMT-07:00', gmt: 'America/Denver'  
 tz: 'GMT-07:00', gmt: 'America/Edmonton'  
 tz: 'GMT-07:00', gmt: 'America/Fort Nelson'  
 tz: 'GMT-07:00', gmt: 'America/Hermosillo'  
 tz: 'GMT-07:00', gmt: 'America/Inuvik'  
 tz: 'GMT-07:00', gmt: 'America/Mazatlan'  
 tz: 'GMT-07:00', gmt: 'America/Ojinaga'  
 tz: 'GMT-07:00', gmt: 'America/Phoenix'  
 tz: 'GMT-07:00', gmt: 'America/Whitehorse'  
 tz: 'GMT-07:00', gmt: 'America/Yellowknife'  
 tz: 'GMT-07:00', gmt: 'Etc/GMT+7'  
 tz: 'GMT-07:00', gmt: 'MST'  
 tz: 'GMT-07:00', gmt: 'MST7MDT'  
 tz: 'GMT-06:00', gmt: 'America/Bahia Banderas'  
 tz: 'GMT-06:00', gmt: 'America/Belize'  
 tz: 'GMT-06:00', gmt: 'America/Chicago'  
 tz: 'GMT-06:00', gmt: 'America/Costa Rica'  
 tz: 'GMT-06:00', gmt: 'America/El Salvador'  
 tz: 'GMT-06:00', gmt: 'America/Guatemala'  
 tz: 'GMT-06:00', gmt: 'America/Indiana/Knox'  
 tz: 'GMT-06:00', gmt: 'America/Indiana/Tell City'  
 tz: 'GMT-06:00', gmt: 'America/Managua'  
 tz: 'GMT-06:00', gmt: 'America/Matamoros'  
 tz: 'GMT-06:00', gmt: 'America/Menominee'  
 tz: 'GMT-06:00', gmt: 'America/Merida'  
 tz: 'GMT-06:00', gmt: 'America/Mexico City'  
 tz: 'GMT-06:00', gmt: 'America/Monterrey'  
 tz: 'GMT-06:00', gmt: 'America/North Dakota/Beulah'  
 tz: 'GMT-06:00', gmt: 'America/North Dakota/Center'  
 tz: 'GMT-06:00', gmt: 'America/North Dakota/New_Salem'  
 tz: 'GMT-06:00', gmt: 'America/Rainy River'  
 tz: 'GMT-06:00', gmt: 'America/Rankin Inlet'  
 tz: 'GMT-06:00', gmt: 'America/Regina'  
 tz: 'GMT-06:00', gmt: 'America/Resolute'  
 tz: 'GMT-06:00', gmt: 'America/Swift Current'  
 tz: 'GMT-06:00', gmt: 'America/Tegucigalpa'  
 tz: 'GMT-06:00', gmt: 'America/Winnipeg'  
 tz: 'GMT-06:00', gmt: 'CST6CDT'  
 tz: 'GMT-06:00', gmt: 'Etc/GMT+6'  
 tz: 'GMT-06:00', gmt: 'Pacific/Galapagos'  
 tz: 'GMT-05:00', gmt: 'America/Atikokan'  
 tz: 'GMT-05:00', gmt: 'America/Bogota'  
 tz: 'GMT-05:00', gmt: 'America/Cancun'  
 tz: 'GMT-05:00', gmt: 'America/Cayman'  
 tz: 'GMT-05:00', gmt: 'America/Detroit'  
 tz: 'GMT-05:00', gmt: 'America/Eirunepe'  
 tz: 'GMT-05:00', gmt: 'America/Grand Turk'  
 tz: 'GMT-05:00', gmt: 'America/Guayaquil'  
 tz: 'GMT-05:00', gmt: 'America/Havana'  
 tz: 'GMT-05:00', gmt: 'America/Indiana/Indianapolis'  
 tz: 'GMT-05:00', gmt: 'America/Indiana/Marengo'  
 tz: 'GMT-05:00', gmt: 'America/Indiana/Petersburg'  
 tz: 'GMT-05:00', gmt: 'America/Indiana/Vevay'  
 tz: 'GMT-05:00', gmt: 'America/Indiana/Vincennes'  
 tz: 'GMT-05:00', gmt: 'America/Indiana/Winamac'  
 tz: 'GMT-05:00', gmt: 'America/Indianapolis'  
 tz: 'GMT-05:00', gmt: 'America/Iqaluit'  
 tz: 'GMT-05:00', gmt: 'America/Jamaica'  
 tz: 'GMT-05:00', gmt: 'America/Kentucky/Louisville'  
 tz: 'GMT-05:00', gmt: 'America/Kentucky/Monticello'  
 tz: 'GMT-05:00', gmt: 'America/Lima'  
 tz: 'GMT-05:00', gmt: 'America/Montreal'  
 tz: 'GMT-05:00', gmt: 'America/Nassau'  
 tz: 'GMT-05:00', gmt: 'America/New York'  
 tz: 'GMT-05:00', gmt: 'America/Nipigon'  
 tz: 'GMT-05:00', gmt: 'America/Panama'  
 tz: 'GMT-05:00', gmt: 'America/Pangnirtung'  
 tz: 'GMT-05:00', gmt: 'America/Port-au-Prince'  
 tz: 'GMT-05:00', gmt: 'America/Rio Branco'  
 tz: 'GMT-05:00', gmt: 'America/Thunder Bay'  
 tz: 'GMT-05:00', gmt: 'America/Toronto'  
 tz: 'GMT-05:00', gmt: 'EST'  
 tz: 'GMT-05:00', gmt: 'EST5EDT'  
 tz: 'GMT-05:00', gmt: 'Etc/GMT+5'  
 tz: 'GMT-05:00', gmt: 'Pacific/Easter'  
 tz: 'GMT-04:00', gmt: 'America/Anguilla'  
 tz: 'GMT-04:00', gmt: 'America/Antigua'  
 tz: 'GMT-04:00', gmt: 'America/Aruba'  
 tz: 'GMT-04:00', gmt: 'America/Barbados'  
 tz: 'GMT-04:00', gmt: 'America/Blanc-Sablon'  
 tz: 'GMT-04:00', gmt: 'America/Boa Vista'  
 tz: 'GMT-04:00', gmt: 'America/Campo Grande'  
 tz: 'GMT-04:00', gmt: 'America/Caracas'  
 tz: 'GMT-04:00', gmt: 'America/Cuiaba'  
 tz: 'GMT-04:00', gmt: 'America/Curacao'  
 tz: 'GMT-04:00', gmt: 'America/Dominica'  
 tz: 'GMT-04:00', gmt: 'America/Glace Bay'  
 tz: 'GMT-04:00', gmt: 'America/Goose Bay'  
 tz: 'GMT-04:00', gmt: 'America/Grenada'  
 tz: 'GMT-04:00', gmt: 'America/Guadeloupe'  
 tz: 'GMT-04:00', gmt: 'America/Guyana'  
 tz: 'GMT-04:00', gmt: 'America/Halifax'  
 tz: 'GMT-04:00', gmt: 'America/Kralendijk'  
 tz: 'GMT-04:00', gmt: 'America/La Paz'  
 tz: 'GMT-04:00', gmt: 'America/Lower Princes'  
 tz: 'GMT-04:00', gmt: 'America/Manaus'  
 tz: 'GMT-04:00', gmt: 'America/Marigot'  
 tz: 'GMT-04:00', gmt: 'America/Martinique'  
 tz: 'GMT-04:00', gmt: 'America/Moncton'  
 tz: 'GMT-04:00', gmt: 'America/Montserrat'  
 tz: 'GMT-04:00', gmt: 'America/Port of_Spain'  
 tz: 'GMT-04:00', gmt: 'America/Porto Velho'  
 tz: 'GMT-04:00', gmt: 'America/Puerto Rico'  
 tz: 'GMT-04:00', gmt: 'America/Santo Domingo'  
 tz: 'GMT-04:00', gmt: 'America/St Barthelemy'  
 tz: 'GMT-04:00', gmt: 'America/St Kitts'  
 tz: 'GMT-04:00', gmt: 'America/St Lucia'  
 tz: 'GMT-04:00', gmt: 'America/St Thomas'  
 tz: 'GMT-04:00', gmt: 'America/St Vincent'  
 tz: 'GMT-04:00', gmt: 'America/Thule'  
 tz: 'GMT-04:00', gmt: 'America/Tortola'  
 tz: 'GMT-04:00', gmt: 'Atlantic/Bermuda'  
 tz: 'GMT-04:00', gmt: 'Etc/GMT+4'  
 tz: 'GMT-03:30', gmt: 'America/St Johns'  
 tz: 'GMT-03:00', gmt: 'America/Araguaina'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/Buenos Aires'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/Catamarca'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/Cordoba'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/Jujuy'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/La Rioja'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/Mendoza'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/Rio Gallegos'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/Salta'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/San Juan'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/San Luis'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/Tucuman'  
 tz: 'GMT-03:00', gmt: 'America/Argentina/Ushuaia'  
 tz: 'GMT-03:00', gmt: 'America/Asuncion'  
 tz: 'GMT-03:00', gmt: 'America/Bahia'  
 tz: 'GMT-03:00', gmt: 'America/Belem'  
 tz: 'GMT-03:00', gmt: 'America/Cayenne'  
 tz: 'GMT-03:00', gmt: 'America/Fortaleza'  
 tz: 'GMT-03:00', gmt: 'America/Godthab'  
 tz: 'GMT-03:00', gmt: 'America/Maceio'  
 tz: 'GMT-03:00', gmt: 'America/Miquelon'  
 tz: 'GMT-03:00', gmt: 'America/Montevideo'  
 tz: 'GMT-03:00', gmt: 'America/Nuuk'  
 tz: 'GMT-03:00', gmt: 'America/Paramaribo'  
 tz: 'GMT-03:00', gmt: 'America/Punta Arenas'  
 tz: 'GMT-03:00', gmt: 'America/Recife'  
 tz: 'GMT-03:00', gmt: 'America/Santarem'  
 tz: 'GMT-03:00', gmt: 'America/Santiago'  
 tz: 'GMT-03:00', gmt: 'America/Sao Paulo'  
 tz: 'GMT-03:00', gmt: 'Antarctica/Palmer'  
 tz: 'GMT-03:00', gmt: 'Antarctica/Rothera'  
 tz: 'GMT-03:00', gmt: 'Atlantic/Stanley'  
 tz: 'GMT-03:00', gmt: 'Etc/GMT+3'  
 tz: 'GMT-02:00', gmt: 'America/Noronha'  
 tz: 'GMT-02:00', gmt: 'Atlantic/South Georgia'  
 tz: 'GMT-02:00', gmt: 'Etc/GMT+2'  
 tz: 'GMT-01:00', gmt: 'America/Scoresbysund'  
 tz: 'GMT-01:00', gmt: 'Atlantic/Azores'  
 tz: 'GMT-01:00', gmt: 'Atlantic/Cape Verde'  
 tz: 'GMT-01:00', gmt: 'Etc/GMT+1'  
 tz: 'GMT+00:00', gmt: 'Africa/Abidjan'  
 tz: 'GMT+00:00', gmt: 'Africa/Accra'  
 tz: 'GMT+00:00', gmt: 'Africa/Bamako'  
 tz: 'GMT+00:00', gmt: 'Africa/Banjul'  
 tz: 'GMT+00:00', gmt: 'Africa/Bissau'  
 tz: 'GMT+00:00', gmt: 'Africa/Conakry'  
 tz: 'GMT+00:00', gmt: 'Africa/Dakar'  
 tz: 'GMT+00:00', gmt: 'Africa/Freetown'  
 tz: 'GMT+00:00', gmt: 'Africa/Lome'  
 tz: 'GMT+00:00', gmt: 'Africa/Monrovia'  
 tz: 'GMT+00:00', gmt: 'Africa/Nouakchott'  
 tz: 'GMT+00:00', gmt: 'Africa/Ouagadougou'  
 tz: 'GMT+00:00', gmt: 'Africa/Sao Tome'  
 tz: 'GMT+00:00', gmt: 'America/Danmarkshavn'  
 tz: 'GMT+00:00', gmt: 'Antarctica/Troll'  
 tz: 'GMT+00:00', gmt: 'Atlantic/Canary'  
 tz: 'GMT+00:00', gmt: 'Atlantic/Faroe'  
 tz: 'GMT+00:00', gmt: 'Atlantic/Madeira'  
 tz: 'GMT+00:00', gmt: 'Atlantic/Reykjavik'  
 tz: 'GMT+00:00', gmt: 'Atlantic/St Helena'  
 tz: 'GMT+00:00', gmt: 'Etc/GMT'  
 tz: 'GMT+00:00', gmt: 'Etc/GMT+0'  
 tz: 'GMT+00:00', gmt: 'Etc/GMT-0'  
 tz: 'GMT+00:00', gmt: 'Etc/GMT0'  
 tz: 'GMT+00:00', gmt: 'Etc/Greenwich'  
 tz: 'GMT+00:00', gmt: 'Etc/Universal'  
 tz: 'GMT+00:00', gmt: 'Etc/Zulu'  
 tz: 'GMT+00:00', gmt: 'Europe/Dublin'  
 tz: 'GMT+00:00', gmt: 'Europe/Guernsey'  
 tz: 'GMT+00:00', gmt: 'Europe/Isle of_Man'  
 tz: 'GMT+00:00', gmt: 'Europe/Jersey'  
 tz: 'GMT+00:00', gmt: 'Europe/Lisbon'  
 tz: 'GMT+00:00', gmt: 'Europe/London'  
 tz: 'GMT+00:00', gmt: 'GMT'  
 tz: 'GMT+00:00', gmt: 'UTC'  
 tz: 'GMT+00:00', gmt: 'WET'  
 tz: 'GMT+01:00', gmt: 'Africa/Algiers'  
 tz: 'GMT+01:00', gmt: 'Africa/Bangui'  
 tz: 'GMT+01:00', gmt: 'Africa/Brazzaville'  
 tz: 'GMT+01:00', gmt: 'Africa/Casablanca'  
 tz: 'GMT+01:00', gmt: 'Africa/Ceuta'  
 tz: 'GMT+01:00', gmt: 'Africa/Douala'  
 tz: 'GMT+01:00', gmt: 'Africa/El Aaiun'  
 tz: 'GMT+01:00', gmt: 'Africa/Kinshasa'  
 tz: 'GMT+01:00', gmt: 'Africa/Lagos'  
 tz: 'GMT+01:00', gmt: 'Africa/Libreville'  
 tz: 'GMT+01:00', gmt: 'Africa/Luanda'  
 tz: 'GMT+01:00', gmt: 'Africa/Malabo'  
 tz: 'GMT+01:00', gmt: 'Africa/Ndjamena'  
 tz: 'GMT+01:00', gmt: 'Africa/Niamey'  
 tz: 'GMT+01:00', gmt: 'Africa/Porto-Novo'  
 tz: 'GMT+01:00', gmt: 'Africa/Tunis'  
 tz: 'GMT+01:00', gmt: 'Arctic/Longyearbyen'  
 tz: 'GMT+01:00', gmt: 'CET'  
 tz: 'GMT+01:00', gmt: 'Etc/GMT-1'  
 tz: 'GMT+01:00', gmt: 'Europe/Amsterdam'  
 tz: 'GMT+01:00', gmt: 'Europe/Andorra'  
 tz: 'GMT+01:00', gmt: 'Europe/Belgrade'  
 tz: 'GMT+01:00', gmt: 'Europe/Berlin'  
 tz: 'GMT+01:00', gmt: 'Europe/Bratislava'  
 tz: 'GMT+01:00', gmt: 'Europe/Brussels'  
 tz: 'GMT+01:00', gmt: 'Europe/Budapest'  
 tz: 'GMT+01:00', gmt: 'Europe/Busingen'  
 tz: 'GMT+01:00', gmt: 'Europe/Copenhagen'  
 tz: 'GMT+01:00', gmt: 'Europe/Gibraltar'  
 tz: 'GMT+01:00', gmt: 'Europe/Ljubljana'  
 tz: 'GMT+01:00', gmt: 'Europe/Luxembourg'  
 tz: 'GMT+01:00', gmt: 'Europe/Madrid'  
 tz: 'GMT+01:00', gmt: 'Europe/Malta'  
 tz: 'GMT+01:00', gmt: 'Europe/Monaco'  
 tz: 'GMT+01:00', gmt: 'Europe/Oslo'  
 tz: 'GMT+01:00', gmt: 'Europe/Paris'  
 tz: 'GMT+01:00', gmt: 'Europe/Podgorica'  
 tz: 'GMT+01:00', gmt: 'Europe/Prague'  
 tz: 'GMT+01:00', gmt: 'Europe/Rome'  
 tz: 'GMT+01:00', gmt: 'Europe/San Marino'  
 tz: 'GMT+01:00', gmt: 'Europe/Sarajevo'  
 tz: 'GMT+01:00', gmt: 'Europe/Skopje'  
 tz: 'GMT+01:00', gmt: 'Europe/Stockholm'  
 tz: 'GMT+01:00', gmt: 'Europe/Tirane'  
 tz: 'GMT+01:00', gmt: 'Europe/Vaduz'  
 tz: 'GMT+01:00', gmt: 'Europe/Vatican'  
 tz: 'GMT+01:00', gmt: 'Europe/Vienna'  
 tz: 'GMT+01:00', gmt: 'Europe/Warsaw'  
 tz: 'GMT+01:00', gmt: 'Europe/Zagreb'  
 tz: 'GMT+01:00', gmt: 'Europe/Zurich'  
 tz: 'GMT+01:00', gmt: 'MET'  
 tz: 'GMT+02:00', gmt: 'Africa/Blantyre'  
 tz: 'GMT+02:00', gmt: 'Africa/Bujumbura'  
 tz: 'GMT+02:00', gmt: 'Africa/Cairo'  
 tz: 'GMT+02:00', gmt: 'Africa/Gaborone'  
 tz: 'GMT+02:00', gmt: 'Africa/Harare'  
 tz: 'GMT+02:00', gmt: 'Africa/Johannesburg'  
 tz: 'GMT+02:00', gmt: 'Africa/Khartoum'  
 tz: 'GMT+02:00', gmt: 'Africa/Kigali'  
 tz: 'GMT+02:00', gmt: 'Africa/Lubumbashi'  
 tz: 'GMT+02:00', gmt: 'Africa/Lusaka'  
 tz: 'GMT+02:00', gmt: 'Africa/Maputo'  
 tz: 'GMT+02:00', gmt: 'Africa/Maseru'  
 tz: 'GMT+02:00', gmt: 'Africa/Mbabane'  
 tz: 'GMT+02:00', gmt: 'Africa/Tripoli'  
 tz: 'GMT+02:00', gmt: 'Africa/Windhoek'  
 tz: 'GMT+02:00', gmt: 'Asia/Amman'  
 tz: 'GMT+02:00', gmt: 'Asia/Beirut'  
 tz: 'GMT+02:00', gmt: 'Asia/Damascus'  
 tz: 'GMT+02:00', gmt: 'Asia/Famagusta'  
 tz: 'GMT+02:00', gmt: 'Asia/Gaza'  
 tz: 'GMT+02:00', gmt: 'Asia/Hebron'  
 tz: 'GMT+02:00', gmt: 'Asia/Jerusalem'  
 tz: 'GMT+02:00', gmt: 'Asia/Nicosia'  
 tz: 'GMT+02:00', gmt: 'EET'  
 tz: 'GMT+02:00', gmt: 'Etc/GMT-2'  
 tz: 'GMT+02:00', gmt: 'Europe/Athens'  
 tz: 'GMT+02:00', gmt: 'Europe/Bucharest'  
 tz: 'GMT+02:00', gmt: 'Europe/Chisinau'  
 tz: 'GMT+02:00', gmt: 'Europe/Helsinki'  
 tz: 'GMT+02:00', gmt: 'Europe/Kaliningrad'  
 tz: 'GMT+02:00', gmt: 'Europe/Kiev'  
 tz: 'GMT+02:00', gmt: 'Europe/Mariehamn'  
 tz: 'GMT+02:00', gmt: 'Europe/Nicosia'  
 tz: 'GMT+02:00', gmt: 'Europe/Riga'  
 tz: 'GMT+02:00', gmt: 'Europe/Sofia'  
 tz: 'GMT+02:00', gmt: 'Europe/Tallinn'  
 tz: 'GMT+02:00', gmt: 'Europe/Uzhgorod'  
 tz: 'GMT+02:00', gmt: 'Europe/Vilnius'  
 tz: 'GMT+02:00', gmt: 'Europe/Zaporozhye'  
 tz: 'GMT+03:00', gmt: 'Africa/Addis Ababa'  
 tz: 'GMT+03:00', gmt: 'Africa/Asmara'  
 tz: 'GMT+03:00', gmt: 'Africa/Dar es_Salaam'  
 tz: 'GMT+03:00', gmt: 'Africa/Djibouti'  
 tz: 'GMT+03:00', gmt: 'Africa/Juba'  
 tz: 'GMT+03:00', gmt: 'Africa/Kampala'  
 tz: 'GMT+03:00', gmt: 'Africa/Mogadishu'  
 tz: 'GMT+03:00', gmt: 'Africa/Nairobi'  
 tz: 'GMT+03:00', gmt: 'Antarctica/Syowa'  
 tz: 'GMT+03:00', gmt: 'Asia/Aden'  
 tz: 'GMT+03:00', gmt: 'Asia/Baghdad'  
 tz: 'GMT+03:00', gmt: 'Asia/Bahrain'  
 tz: 'GMT+03:00', gmt: 'Asia/Istanbul'  
 tz: 'GMT+03:00', gmt: 'Asia/Kuwait'  
 tz: 'GMT+03:00', gmt: 'Asia/Qatar'  
 tz: 'GMT+03:00', gmt: 'Asia/Riyadh'  
 tz: 'GMT+03:00', gmt: 'Etc/GMT-3'  
 tz: 'GMT+03:00', gmt: 'Europe/Istanbul'  
 tz: 'GMT+03:00', gmt: 'Europe/Kirov'  
 tz: 'GMT+03:00', gmt: 'Europe/Minsk'  
 tz: 'GMT+03:00', gmt: 'Europe/Moscow'  
 tz: 'GMT+03:00', gmt: 'Europe/Simferopol'  
 tz: 'GMT+03:00', gmt: 'Indian/Antananarivo'  
 tz: 'GMT+03:00', gmt: 'Indian/Comoro'  
 tz: 'GMT+03:00', gmt: 'Indian/Mayotte'  
 tz: 'GMT+03:30', gmt: 'Asia/Tehran'  
 tz: 'GMT+04:00', gmt: 'Asia/Baku'  
 tz: 'GMT+04:00', gmt: 'Asia/Dubai'  
 tz: 'GMT+04:00', gmt: 'Asia/Muscat'  
 tz: 'GMT+04:00', gmt: 'Asia/Tbilisi'  
 tz: 'GMT+04:00', gmt: 'Asia/Yerevan'  
 tz: 'GMT+04:00', gmt: 'Etc/GMT-4'  
 tz: 'GMT+04:00', gmt: 'Europe/Astrakhan'  
 tz: 'GMT+04:00', gmt: 'Europe/Samara'  
 tz: 'GMT+04:00', gmt: 'Europe/Saratov'  
 tz: 'GMT+04:00', gmt: 'Europe/Ulyanovsk'  
 tz: 'GMT+04:00', gmt: 'Europe/Volgograd'  
 tz: 'GMT+04:00', gmt: 'Indian/Mahe'  
 tz: 'GMT+04:00', gmt: 'Indian/Mauritius'  
 tz: 'GMT+04:00', gmt: 'Indian/Reunion'  
 tz: 'GMT+04:30', gmt: 'Asia/Kabul'  
 tz: 'GMT+05:00', gmt: 'Antarctica/Mawson'  
 tz: 'GMT+05:00', gmt: 'Asia/Aqtau'  
 tz: 'GMT+05:00', gmt: 'Asia/Aqtobe'  
 tz: 'GMT+05:00', gmt: 'Asia/Ashgabat'  
 tz: 'GMT+05:00', gmt: 'Asia/Atyrau'  
 tz: 'GMT+05:00', gmt: 'Asia/Dushanbe'  
 tz: 'GMT+05:00', gmt: 'Asia/Karachi'  
 tz: 'GMT+05:00', gmt: 'Asia/Oral'  
 tz: 'GMT+05:00', gmt: 'Asia/Qyzylorda'  
 tz: 'GMT+05:00', gmt: 'Asia/Samarkand'  
 tz: 'GMT+05:00', gmt: 'Asia/Tashkent'  
 tz: 'GMT+05:00', gmt: 'Asia/Yekaterinburg'  
 tz: 'GMT+05:00', gmt: 'Etc/GMT-5'  
 tz: 'GMT+05:00', gmt: 'Indian/Kerguelen'  
 tz: 'GMT+05:00', gmt: 'Indian/Maldives'  
 tz: 'GMT+05:30', gmt: 'Asia/Calcutta'  
 tz: 'GMT+05:30', gmt: 'Asia/Colombo'  
 tz: 'GMT+05:30', gmt: 'Asia/Kolkata'  
 tz: 'GMT+05:45', gmt: 'Asia/Kathmandu'  
 tz: 'GMT+05:45', gmt: 'Asia/Katmandu'  
 tz: 'GMT+06:00', gmt: 'Antarctica/Vostok'  
 tz: 'GMT+06:00', gmt: 'Asia/Almaty'  
 tz: 'GMT+06:00', gmt: 'Asia/Bishkek'  
 tz: 'GMT+06:00', gmt: 'Asia/Dhaka'  
 tz: 'GMT+06:00', gmt: 'Asia/Omsk'  
 tz: 'GMT+06:00', gmt: 'Asia/Qostanay'  
 tz: 'GMT+06:00', gmt: 'Asia/Thimphu'  
 tz: 'GMT+06:00', gmt: 'Asia/Urumqi'  
 tz: 'GMT+06:00', gmt: 'Etc/GMT-6'  
 tz: 'GMT+06:00', gmt: 'Indian/Chagos'  
 tz: 'GMT+06:30', gmt: 'Asia/Yangon'  
 tz: 'GMT+06:30', gmt: 'Indian/Cocos'  
 tz: 'GMT+07:00', gmt: 'Antarctica/Davis'  
 tz: 'GMT+07:00', gmt: 'Asia/Bangkok'  
 tz: 'GMT+07:00', gmt: 'Asia/Barnaul'  
 tz: 'GMT+07:00', gmt: 'Asia/Ho Chi_Minh'  
 tz: 'GMT+07:00', gmt: 'Asia/Hovd'  
 tz: 'GMT+07:00', gmt: 'Asia/Jakarta'  
 tz: 'GMT+07:00', gmt: 'Asia/Krasnoyarsk'  
 tz: 'GMT+07:00', gmt: 'Asia/Novokuznetsk'  
 tz: 'GMT+07:00', gmt: 'Asia/Novosibirsk'  
 tz: 'GMT+07:00', gmt: 'Asia/Phnom Penh'  
 tz: 'GMT+07:00', gmt: 'Asia/Pontianak'  
 tz: 'GMT+07:00', gmt: 'Asia/Tomsk'  
 tz: 'GMT+07:00', gmt: 'Asia/Vientiane'  
 tz: 'GMT+07:00', gmt: 'Etc/GMT-7'  
 tz: 'GMT+07:00', gmt: 'Indian/Christmas'  
 tz: 'GMT+08:00', gmt: 'Asia/Brunei'  
 tz: 'GMT+08:00', gmt: 'Asia/Choibalsan'  
 tz: 'GMT+08:00', gmt: 'Asia/Hong Kong'  
 tz: 'GMT+08:00', gmt: 'Asia/Irkutsk'  
 tz: 'GMT+08:00', gmt: 'Asia/Kuala Lumpur'  
 tz: 'GMT+08:00', gmt: 'Asia/Kuching'  
 tz: 'GMT+08:00', gmt: 'Asia/Macau'  
 tz: 'GMT+08:00', gmt: 'Asia/Makassar'  
 tz: 'GMT+08:00', gmt: 'Asia/Manila'  
 tz: 'GMT+08:00', gmt: 'Asia/Shanghai'  
 tz: 'GMT+08:00', gmt: 'Asia/Singapore'  
 tz: 'GMT+08:00', gmt: 'Asia/Taipei'  
 tz: 'GMT+08:00', gmt: 'Asia/Ulaanbaatar'  
 tz: 'GMT+08:00', gmt: 'Australia/Perth'  
 tz: 'GMT+08:00', gmt: 'Etc/GMT-8'  
 tz: 'GMT+08:45', gmt: 'Australia/Eucla'  
 tz: 'GMT+09:00', gmt: 'Asia/Chita'  
 tz: 'GMT+09:00', gmt: 'Asia/Dili'  
 tz: 'GMT+09:00', gmt: 'Asia/Jayapura'  
 tz: 'GMT+09:00', gmt: 'Asia/Khandyga'  
 tz: 'GMT+09:00', gmt: 'Asia/Pyongyang'  
 tz: 'GMT+09:00', gmt: 'Asia/Seoul'  
 tz: 'GMT+09:00', gmt: 'Asia/Tokyo'  
 tz: 'GMT+09:00', gmt: 'Asia/Yakutsk'  
 tz: 'GMT+09:00', gmt: 'Etc/GMT-9'  
 tz: 'GMT+09:00', gmt: 'Pacific/Palau'  
 tz: 'GMT+09:30', gmt: 'Australia/Darwin'  
 tz: 'GMT+10:00', gmt: 'Antarctica/DumontDUrville'  
 tz: 'GMT+10:00', gmt: 'Asia/Ust-Nera'  
 tz: 'GMT+10:00', gmt: 'Asia/Vladivostok'  
 tz: 'GMT+10:00', gmt: 'Australia/Brisbane'  
 tz: 'GMT+10:00', gmt: 'Australia/Lindeman'  
 tz: 'GMT+10:00', gmt: 'Etc/GMT-10'  
 tz: 'GMT+10:00', gmt: 'Pacific/Chuuk'  
 tz: 'GMT+10:00', gmt: 'Pacific/Guam'  
 tz: 'GMT+10:00', gmt: 'Pacific/Port Moresby'  
 tz: 'GMT+10:00', gmt: 'Pacific/Saipan'  
 tz: 'GMT+10:30', gmt: 'Australia/Adelaide'  
 tz: 'GMT+10:30', gmt: 'Australia/Broken Hill'  
 tz: 'GMT+11:00', gmt: 'Antarctica/Casey'  
 tz: 'GMT+11:00', gmt: 'Antarctica/Macquarie'  
 tz: 'GMT+11:00', gmt: 'Asia/Magadan'  
 tz: 'GMT+11:00', gmt: 'Asia/Sakhalin'  
 tz: 'GMT+11:00', gmt: 'Asia/Srednekolymsk'  
 tz: 'GMT+11:00', gmt: 'Australia/Currie'  
 tz: 'GMT+11:00', gmt: 'Australia/Hobart'  
 tz: 'GMT+11:00', gmt: 'Australia/Lord Howe'  
 tz: 'GMT+11:00', gmt: 'Australia/Melbourne'  
 tz: 'GMT+11:00', gmt: 'Australia/Sydney'  
 tz: 'GMT+11:00', gmt: 'Etc/GMT-11'  
 tz: 'GMT+11:00', gmt: 'Pacific/Bougainville'  
 tz: 'GMT+11:00', gmt: 'Pacific/Efate'  
 tz: 'GMT+11:00', gmt: 'Pacific/Guadalcanal'  
 tz: 'GMT+11:00', gmt: 'Pacific/Kosrae'  
 tz: 'GMT+11:00', gmt: 'Pacific/Noumea'  
 tz: 'GMT+11:00', gmt: 'Pacific/Pohnpei'  
 tz: 'GMT+12:00', gmt: 'Asia/Anadyr'  
 tz: 'GMT+12:00', gmt: 'Asia/Kamchatka'  
 tz: 'GMT+12:00', gmt: 'Etc/GMT-12'  
 tz: 'GMT+12:00', gmt: 'Pacific/Fiji'  
 tz: 'GMT+12:00', gmt: 'Pacific/Funafuti'  
 tz: 'GMT+12:00', gmt: 'Pacific/Kwajalein'  
 tz: 'GMT+12:00', gmt: 'Pacific/Majuro'  
 tz: 'GMT+12:00', gmt: 'Pacific/Nauru'  
 tz: 'GMT+12:00', gmt: 'Pacific/Norfolk'  
 tz: 'GMT+12:00', gmt: 'Pacific/Tarawa'  
 tz: 'GMT+12:00', gmt: 'Pacific/Wake'  
 tz: 'GMT+12:00', gmt: 'Pacific/Wallis'  
 tz: 'GMT+13:00', gmt: 'Antarctica/McMurdo'  
 tz: 'GMT+13:00', gmt: 'Etc/GMT-13'  
 tz: 'GMT+13:00', gmt: 'Pacific/Auckland'  
 tz: 'GMT+13:00', gmt: 'Pacific/Enderbury'  
 tz: 'GMT+13:00', gmt: 'Pacific/Fakaofo'  
 tz: 'GMT+13:00', gmt: 'Pacific/Tongatapu'  
 tz: 'GMT+13:45', gmt: 'Pacific/Chatham'  
 tz: 'GMT+14:00', gmt: 'Etc/GMT-14'  
 tz: 'GMT+14:00', gmt: 'Pacific/Apia'  
 tz: 'GMT+14:00', gmt: 'Pacific/Kiritimati'

---


## 语言

语言Language列表：注意传参时填code，如code: 'zh-CN' en: 'Chinese' nation: '中国 内地' 传参时填zh-CN

cc:'ad'  code:'ca-ES'  prefix:'ca'  en:'Catalan'  nation:'安道尔'  lang:'加泰罗尼亚语'
cc:'af'  code:'prs-AF'  prefix:'prs'  en:'Dari'  nation:'阿富汗'  lang:'达里语'
cc:'af'  code:'ps-AF'  prefix:'ps'  en:'Pashto'  nation:'阿富汗'  lang:'普什图语'
cc:'al'  code:'sq-AL'  prefix:'sq'  en:'Albanian'  nation:'阿尔巴尼亚'  lang:'阿尔巴尼亚语'
cc:'am'  code:'hy-AM'  prefix:'hy'  en:'Armenian'  nation:'亚美尼亚'  lang:'亚美尼亚语'
cc:'ao'  code:'pt-PT'  prefix:'pt'  en:'Portuguese'  nation:'安哥拉'  lang:'葡萄牙语'
cc:'aq'  code:'en-US'  prefix:'en'  en:'English'  nation:'南极洲'  lang:'英语'
cc:'ar'  code:'es-AR'  prefix:'es'  en:'Spanish'  nation:'阿根廷'  lang:'西班牙语'
cc:'as'  code:'en-US'  prefix:'en'  en:'English'  nation:'美属萨摩亚'  lang:'英语'
cc:'at'  code:'de-AT'  prefix:'de'  en:'German'  nation:'奥地利'  lang:'德语'
cc:'ag'  code:'en-US'  prefix:'en'  en:'English'  nation:'安提瓜和巴布达'  lang:'英语'
cc:'ai'  code:'en-US'  prefix:'en'  en:'English'  nation:'安圭拉'  lang:'英语'
cc:'ae'  code:'ar-AE'  prefix:'ar'  en:'Arabic'  nation:'阿联酋'  lang:'阿拉伯语'
cc:'ax'  code:'sv-SE'  prefix:'sv'  en:'Swedish'  nation:'奥兰群岛'  lang:'瑞典语'
cc:'ax'  code:'fi-FI'  prefix:'fi'  en:'Finnish'  nation:'奥兰群岛'  lang:'芬兰语'
cc:'az'  code:'az-Latn-AZ'  prefix:'az'  en:'Azerbaijani'  nation:'阿塞拜疆'  lang:'阿塞拜疆语'
cc:'az'  code:'az-Cyrl-AZ'  prefix:'az'  en:'Azerbaijani'  nation:'阿塞拜疆'  lang:'阿塞拜疆语'
cc:'ba'  code:'bs-BA'  prefix:'bs'  en:'Bosnian'  nation:'波黑'  lang:'波斯尼亚语'
cc:'ba'  code:'hr-BA'  prefix:'hr'  en:'Croatian'  nation:'波黑'  lang:'克罗地亚语'
cc:'ba'  code:'sr-BA'  prefix:'sr'  en:'Serbian'  nation:'波黑'  lang:'塞尔维亚语'
cc:'aw'  code:'nl-NL'  prefix:'nl'  en:'Dutch'  nation:'阿鲁巴'  lang:'荷兰语'
cc:'bd'  code:'bn-BD'  prefix:'bn'  en:'Bengali'  nation:'孟加拉'  lang:'孟加拉语'
cc:'au'  code:'en-AU'  prefix:'en'  en:'English'  nation:'澳大利亚'  lang:'英语'
cc:'bf'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'布基纳法索'  lang:'法语'
cc:'bg'  code:'bg-BG'  prefix:'bg'  en:'Bulgarian'  nation:'保加利亚'  lang:'保加利亚语'
cc:'bh'  code:'ar-BH'  prefix:'ar'  en:'Arabic'  nation:'巴林'  lang:'阿拉伯语'
cc:'bj'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'贝宁'  lang:'法语'
cc:'bi'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'布隆迪'  lang:'法语'
cc:'bi'  code:'en-US'  prefix:'en'  en:'English'  nation:'布隆迪'  lang:'英语'
cc:'bm'  code:'en-US'  prefix:'en'  en:'English'  nation:'百慕大'  lang:'英语'
cc:'bl'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'圣巴泰勒米岛'  lang:'法语'
cc:'bb'  code:'en-US'  prefix:'en'  en:'English'  nation:'巴巴多斯'  lang:'英语'
cc:'bo'  code:'quz-BO'  prefix:'quz'  en:'Quechua'  nation:'玻利维亚'  lang:'克丘亚语'
cc:'be'  code:'fr-BE'  prefix:'fr'  en:'French'  nation:'比利时'  lang:'法语'
cc:'bq'  code:'nl-NL'  prefix:'nl'  en:'Dutch'  nation:'荷兰加勒比区'  lang:'荷兰语'
cc:'br'  code:'pt-BR'  prefix:'pt'  en:'Portuguese'  nation:'巴西'  lang:'葡萄牙语'
cc:'bs'  code:'en-US'  prefix:'en'  en:'English'  nation:'巴哈马'  lang:'英语'
cc:'bt'  code:'en-US'  prefix:'en'  en:'English'  nation:'不丹'  lang:'英语'
cc:'bv'  code:''  prefix:''    nation:'布韦岛'  lang:''
cc:'bw'  code:'tn-ZA'  prefix:'tn'  en:'Tswana'  nation:'博茨瓦纳'  lang:'茨瓦纳语'
cc:'by'  code:'be-BY'  prefix:'be'  en:'Belarus'  nation:'白俄罗斯'  lang:'白俄罗斯语'
cc:'bz'  code:'en-BZ'  prefix:'en'  en:'English'  nation:'伯利兹'  lang:'英语'
cc:'ca'  code:'fr-CA'  prefix:'fr'  en:'French'  nation:'加拿大'  lang:'法语'
cc:'cc'  code:''  prefix:''    nation:'科科斯群岛'  lang:''
cc:'bn'  code:'ms-BN'  prefix:'ms'  en:'Malay'  nation:'文莱'  lang:'马来语'
cc:'cf'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'中非'  lang:'法语'
cc:'cl'  code:'arn-CL'  prefix:'arn'  en:'Mapdangan'  nation:'智利'  lang:'马普丹冈语'
cc:'cm'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'喀麦隆'  lang:'法语'
cc:'cm'  code:'en-US'  prefix:'en'  en:'English'  nation:'喀麦隆'  lang:'英语'
cc:'co'  code:'es-CO'  prefix:'es'  en:'Spanish'  nation:'哥伦比亚'  lang:'西班牙语'
cc:'cr'  code:'es-CR'  prefix:'es'  en:'Spanish'  nation:'哥斯达黎加'  lang:'西班牙语'
cc:'cv'  code:'pt-PT'  prefix:'pt'  en:'Portuguese'  nation:'佛得角'  lang:'葡萄牙语'
cc:'cu'  code:'es-ES'  prefix:'es'  en:'Spanish'  nation:'古巴'  lang:'西班牙语'
cc:'cx'  code:'en-US'  prefix:'en'  en:'English'  nation:'圣诞岛'  lang:'英语'
cc:'cy'  code:'el-GR'  prefix:'el'  en:'Greek'  nation:'塞浦路斯'  lang:'希腊语'
cc:'cy'  code:'tr-TR'  prefix:'tr'  en:'Turkish'  nation:'塞浦路斯'  lang:'土耳其语'
cc:'cz'  code:'cs-CZ'  prefix:'cs'  en:'Czech'  nation:'捷克'  lang:'捷克语'
cc:'de'  code:'de-DE'  prefix:'de'  en:'German'  nation:'德国'  lang:'德语'
cc:'dj'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'吉布提'  lang:'法语'
cc:'dj'  code:'ar-SA'  prefix:'ar'  en:'Arabic'  nation:'吉布提'  lang:'阿拉伯语'
cc:'dk'  code:'da-DK'  prefix:'da'  en:'Danish'  nation:'丹麦'  lang:'丹麦语'
cc:'dm'  code:'en-US'  prefix:'en'  en:'English'  nation:'多米尼克'  lang:'英语'
cc:'do'  code:'es-DO'  prefix:'es'  en:'Spanish'  nation:'多米尼加'  lang:'西班牙语'
cc:'dz'  code:'ar-DZ'  prefix:'ar'  en:'Arabic'  nation:'阿尔及利亚'  lang:'阿拉伯语'
cc:'ec'  code:'quz-EC'  prefix:'quz'  en:'Quechua'  nation:'厄瓜多尔'  lang:'克丘亚语'
cc:'ee'  code:'et-EE'  prefix:'et'  en:'Estonian'  nation:'爱沙尼亚'  lang:'爱沙尼亚语'
cc:'eh'  code:'ar-SA'  prefix:'ar'  en:'Arabic'  nation:'西撒哈拉'  lang:'阿拉伯语'
cc:'er'  code:'ar-SA'  prefix:'ar'  en:'Arabic'  nation:'厄立特里亚'  lang:'阿拉伯语'
cc:'er'  code:'en-US'  prefix:'en'  en:'English'  nation:'厄立特里亚'  lang:'英语'
cc:'es'  code:'es-ES'  prefix:'es'  en:'Spanish'  nation:'西班牙'  lang:'西班牙语'
cc:'eg'  code:'ar-EG'  prefix:'ar'  en:'Arabic'  nation:'埃及'  lang:'阿拉伯语'
cc:'fi'  code:'se-FI'  prefix:'se'  en:'Northern Sami' nation:'芬兰'  lang:'北萨米语'
cc:'fj'  code:'en-US'  prefix:'en'  en:'English'  nation:'斐济群岛'  lang:'英语'
cc:'fk'  code:'es-ES'  prefix:'es'  en:'Spanish'  nation:'马尔维纳斯群岛（福克兰）'  lang:'西班牙语'
cc:'fk'  code:'en-US'  prefix:'en'  en:'English'  nation:'马尔维纳斯群岛（福克兰）'  lang:'英语'
cc:'ch'  code:'de-CH'  prefix:'de'  en:'German'  nation:'瑞士'  lang:'德语'
cc:'fo'  code:'fo-FO'  prefix:'fo'  en:'Faroese'  nation:'法罗群岛'  lang:'法罗语'
cc:'fr'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'法国'  lang:'法语'
cc:'fm'  code:'en-US'  prefix:'en'  en:'English'  nation:'密克罗尼西亚联邦'  lang:'英语'
cc:'ga'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'加蓬'  lang:'法语'
cc:'gd'  code:'en-US'  prefix:'en'  en:'English'  nation:'格林纳达'  lang:'英语'
cc:'ge'  code:'ka-GE'  prefix:'ka'  en:'Georgian'  nation:'格鲁吉亚'  lang:'格鲁吉亚语'
cc:'gf'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'法属圭亚那'  lang:'法语'
cc:'gh'  code:'en-US'  prefix:'en'  en:'English'  nation:'加纳'  lang:'英语'
cc:'gi'  code:'en-US'  prefix:'en'  en:'English'  nation:'直布罗陀'  lang:'英语'
cc:'gl'  code:'kl-GL'  prefix:'kl'  en:'Greenland'  nation:'格陵兰'  lang:'格陵兰语'
cc:'gn'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'几内亚'  lang:'法语'
cc:'gp'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'瓜德罗普'  lang:'法语'
cc:'gq'  code:'es-ES'  prefix:'es'  en:'Spanish'  nation:'赤道几内亚'  lang:'西班牙语'
cc:'gq'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'赤道几内亚'  lang:'法语'
cc:'gq'  code:'pt-PT'  prefix:'pt'  en:'Portuguese'  nation:'赤道几内亚'  lang:'葡萄牙语'
cc:'gr'  code:'el-GR'  prefix:'el'  en:'Greek'  nation:'希腊'  lang:'希腊语'
cc:'gs'  code:'en-US'  prefix:'en'  en:'English'  nation:'南乔治亚岛和南桑威奇群岛'  lang:'英语'
cc:'gt'  code:'qut-GT'  prefix:'qut'  en:'Keeche'  nation:'危地马拉'  lang:'基切语'
cc:'gu'  code:'en-US'  prefix:'en'  en:'English'  nation:'关岛'  lang:'英语'
cc:'gw'  code:'pt-PT'  prefix:'pt'  en:'Portuguese'  nation:'几内亚比绍'  lang:'葡萄牙语'
cc:'gy'  code:'en-US'  prefix:'en'  en:'English'  nation:'圭亚那'  lang:'英语'
cc:'hk'  code:'zh-HK'  prefix:'zh'  en:'Chinese'  nation:'中国香港'  lang:'中文'
cc:'hm'  code:''  prefix:''    nation:'赫德岛和麦克唐纳群岛'  lang:''
cc:'hn'  code:'es-HN'  prefix:'es'  en:'Spanish'  nation:'洪都拉斯'  lang:'西班牙语'
cc:'hr'  code:'hr-HR'  prefix:'hr'  en:'Croatian'  nation:'克罗地亚'  lang:'克罗地亚语'
cc:'hu'  code:'hu-HU'  prefix:'hu'  en:'Hungarian'  nation:'匈牙利'  lang:'匈牙利语'
cc:'il'  code:'he-IL'  prefix:'he'  en:'Hebrew'  nation:'以色列'  lang:'希伯来语'
cc:'ie'  code:'ga-IE'  prefix:'ga'  en:'Irish'  nation:'爱尔兰'  lang:'爱尔兰语'
cc:'id'  code:'id-ID'  prefix:'id'  en:'Indonesian'  nation:'印尼'  lang:'印度尼西亚语'
cc:'ht'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'海地'  lang:'法语'
cc:'im'  code:'en-US'  prefix:'en'  en:'English'  nation:'马恩岛'  lang:'英语'
cc:'io'  code:'en-GB'  prefix:'en'  en:'English'  nation:'英属印度洋领地'  lang:'英语'
cc:'in'  code:'hi-IN'  prefix:'hi'  en:'Hindi'  nation:'印度'  lang:'印地语'
cc:'is'  code:'is-IS'  prefix:'is'  en:'Island'  nation:'冰岛'  lang:'冰岛语'
cc:'ir'  code:'fa-IR'  prefix:'fa'  en:'Persian'  nation:'伊朗'  lang:'波斯语'
cc:'iq'  code:'ar-IQ'  prefix:'ar'  en:'Arabic'  nation:'伊拉克'  lang:'阿拉伯语'
cc:'it'  code:'it-IT'  prefix:'it'  en:'Italian'  nation:'意大利'  lang:'意大利语'
cc:'je'  code:'en-US'  prefix:'en'  en:'English'  nation:'泽西岛'  lang:'英语'
cc:'je'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'泽西岛'  lang:'法语'
cc:'jm'  code:'en-JM'  prefix:'en'  en:'English'  nation:'牙买加'  lang:'英语'
cc:'jo'  code:'ar-JO'  prefix:'ar'  en:'Arabic'  nation:'约旦'  lang:'阿拉伯语'
cc:'jp'  code:'ja-JP'  prefix:'ja'  en:'Japanese'  nation:'日本'  lang:'日语'
cc:'kh'  code:'km-KH'  prefix:'km'  en:'Khmer'  nation:'柬埔寨'  lang:'高棉语'
cc:'ki'  code:'en-US'  prefix:'en'  en:'English'  nation:'基里巴斯'  lang:'英语'
cc:'km'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'科摩罗'  lang:'法语'
cc:'km'  code:'ar-SA'  prefix:'ar'  en:'Arabic'  nation:'科摩罗'  lang:'阿拉伯语'
cc:'kw'  code:'ar-KW'  prefix:'ar'  en:'Arabic Language' nation:'科威特'  lang:'阿拉伯语'
cc:'ky'  code:'en-US'  prefix:'en'  en:'English'  nation:'开曼群岛'  lang:'英语'
cc:'li'  code:'de-LI'  prefix:'de'  en:'German'  nation:'列支敦士登'  lang:'德语'
cc:'lk'  code:'si-LK'  prefix:'si'  en:'Sinhala'  nation:'斯里兰卡'  lang:'僧伽罗语'
cc:'lb'  code:'ar-LB'  prefix:'ar'  en:'Arabic'  nation:'黎巴嫩'  lang:'阿拉伯语'
cc:'lt'  code:'lt-LT'  prefix:'lt'  en:'Lithuanian'  nation:'立陶宛'  lang:'立陶宛语'
cc:'lu'  code:'de-LU'  prefix:'de'  en:'German'  nation:'卢森堡'  lang:'德语'
cc:'lr'  code:'en-US'  prefix:'en'  en:'English'  nation:'利比里亚'  lang:'英语'
cc:'lv'  code:'lv-LV'  prefix:'lv'  en:'Latvian'  nation:'拉脱维亚'  lang:'拉脱维亚语'
cc:'ly'  code:'ar-LY'  prefix:'ar'  en:'Arabic'  nation:'利比亚'  lang:'阿拉伯语'
cc:'ma'  code:'ar-MA'  prefix:'ar'  en:'Arabic'  nation:'摩洛哥'  lang:'阿拉伯语'
cc:'mc'  code:'fr-MC'  prefix:'fr'  en:'French'  nation:'摩纳哥'  lang:'法语'
cc:'md'  code:'ro-RO'  prefix:'ro'  en:'Romanian'  nation:'摩尔多瓦'  lang:'罗马尼亚语'
cc:'me'  code:'sr-Latn-ME'  prefix:'sr'  en:'Serbian'  nation:'黑山'  lang:'塞尔维亚语'
cc:'mf'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'法属圣马丁'  lang:'法语'
cc:'mg'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'马达加斯加'  lang:'法语'
cc:'mh'  code:'en-US'  prefix:'en'  en:'English'  nation:'马绍尔群岛'  lang:'英语'
cc:'ls'  code:'en-US'  prefix:'en'  en:'English'  nation:'莱索托'  lang:'英语'
cc:'mk'  code:'mk-MK'  prefix:'mk'  en:'Macedonian'  nation:'马其顿'  lang:'马其顿语'
cc:'mq'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'马提尼克'  lang:'法语'
cc:'mr'  code:'ar-SA'  prefix:'ar'  en:'Arabic'  nation:'毛里塔尼亚'  lang:'阿拉伯语'
cc:'ms'  code:'en-US'  prefix:'en'  en:'English'  nation:'蒙塞拉特岛'  lang:'英语'
cc:'mt'  code:'mt-MT'  prefix:'mt'  en:'Maltese'  nation:'马耳他'  lang:'马耳他语'
cc:'mv'  code:'dv-MV'  prefix:'dv'  en:'Dhivehi'  nation:'马尔代夫'  lang:'迪维希语'
cc:'mw'  code:'en-US'  prefix:'en'  en:'English'  nation:'马拉维'  lang:'英语'
cc:'mx'  code:'es-MX'  prefix:'es'  en:'Spanish'  nation:'墨西哥'  lang:'西班牙语'
cc:'ml'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'马里'  lang:'法语'
cc:'my'  code:'ms-MY'  prefix:'ms'  en:'Malay'  nation:'马来西亚'  lang:'马来语'
cc:'na'  code:'en-US'  prefix:'en'  en:'English'  nation:'纳米比亚'  lang:'英语'
cc:'ne'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'尼日尔'  lang:'法语'
cc:'nf'  code:'en-US'  prefix:'en'  en:'English'  nation:'诺福克岛'  lang:'英语'
cc:'ng'  code:'ha-Latn-NG'  prefix:'ha'  en:'Hausa'  nation:'尼日利亚'  lang:'豪撒语'
cc:'ni'  code:'es-NI'  prefix:'es'  en:'Spain'  nation:'尼加拉瓜'  lang:'西班牙语'
cc:'nl'  code:'fy-NL'  prefix:'fy'  en:'Frisian'  nation:'荷兰'  lang:'弗里西亚语'
cc:'no'  code:'se-NO'  prefix:'se'  en:'Northern Sami' nation:'挪威'  lang:'北萨米语'
cc:'np'  code:'ne-NP'  prefix:'ne'  en:'Nepal'  nation:'尼泊尔'  lang:'尼泊尔语'
cc:'nr'  code:'en-US'  prefix:'en'  en:'English'  nation:'瑙鲁'  lang:'英语'
cc:'om'  code:'ar-OM'  prefix:'ar'  en:'Arabic'  nation:'阿曼'  lang:'阿拉伯语'
cc:'pa'  code:'es-PA'  prefix:'es'  en:'Spanish'  nation:'巴拿马'  lang:'西班牙语'
cc:'pe'  code:'quz-PE'  prefix:'quz'  en:'Quechua'  nation:'秘鲁'  lang:'克丘亚语'
cc:'mm'  code:''  prefix:''    nation:'缅甸'  lang:''
cc:'pf'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'法属波利尼西亚'  lang:'法语'
cc:'mo'  code:'zh-MO'  prefix:'zh'  en:'Chinese'  nation:'中国澳门'  lang:'中文'
cc:'ph'  code:'fil-PH'  prefix:'fil'  en:'Philippine'  nation:'菲律宾'  lang:'菲律宾语'
cc:'pg'  code:'en-US'  prefix:'en'  en:'English'  nation:'巴布亚新几内亚'  lang:'英语'
cc:'pl'  code:'pl-PL'  prefix:'pl'  en:'Polish'  nation:'波兰'  lang:'波兰语'
cc:'pk'  code:'ur-PK'  prefix:'ur'  en:'Urdu'  nation:'巴基斯坦'  lang:'乌尔都语'
cc:'ps'  code:'ar-SA'  prefix:'ar'  en:'Arabic'  nation:'巴勒斯坦'  lang:'阿拉伯语'
cc:'pr'  code:'es-PR'  prefix:'es'  en:'Spain Language' nation:'波多黎各'  lang:'西班牙语'
cc:'pn'  code:'en-US'  prefix:'en'  en:'English'  nation:'皮特凯恩群岛'  lang:'英语'
cc:'pw'  code:'en-US'  prefix:'en'  en:'English'  nation:'帕劳'  lang:'英语'
cc:'qa'  code:'ar-QA'  prefix:'ar'  en:'Arabic'  nation:'卡塔尔'  lang:'阿拉伯语'
cc:'ro'  code:'ro-RO'  prefix:'ro'  en:'Romanian'  nation:'罗马尼亚'  lang:'罗马尼亚语'
cc:'re'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'留尼汪'  lang:'法语'
cc:'rs'  code:'sr-Latn-RS'  prefix:'sr'  en:'Serbian'  nation:'塞尔维亚'  lang:'塞尔维亚语'
cc:'py'  code:'es-PY'  prefix:'es'  en:'Spanish'  nation:'巴拉圭'  lang:'西班牙语'
cc:'ru'  code:'ru-RU'  prefix:'ru'  en:'Russian'  nation:'俄罗斯'  lang:'俄语'
cc:'sb'  code:'en-US'  prefix:'en'  en:'English'  nation:'所罗门群岛'  lang:'英语'
cc:'se'  code:'se-SE'  prefix:'se'  en:'Northern Sami' nation:'瑞典'  lang:'北萨米语'
cc:'sc'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'塞舌尔'  lang:'法语'
cc:'sc'  code:'en-US'  prefix:'en'  en:'English'  nation:'塞舌尔'  lang:'英语'
cc:'sg'  code:'en-SG'  prefix:'en'  en:'English'  nation:'新加坡'  lang:'英语'
cc:'sd'  code:'ar-SA'  prefix:'ar'  en:'Arabic'  nation:'苏丹'  lang:'阿拉伯语'
cc:'sd'  code:'en-US'  prefix:'en'  en:'English'  nation:'苏丹'  lang:'英语'
cc:'si'  code:'sl-SI'  prefix:'sl'  en:'Slovenian'  nation:'斯洛文尼亚'  lang:'斯洛文尼亚语'
cc:'sj'  code:'nn-no'  prefix:'no'  en:'Norwegian'  nation:'斯瓦尔巴群岛和扬马延岛'  lang:'挪威语'
cc:'sk'  code:'sk-SK'  prefix:'sk'  en:'Slovak'  nation:'斯洛伐克'  lang:'斯洛伐克语'
cc:'sl'  code:'en-US'  prefix:'en'  en:'English'  nation:'塞拉利昂'  lang:'英语'
cc:'sm'  code:'it-IT'  prefix:'it'  en:'Italian'  nation:'圣马力诺'  lang:'意大利语'
cc:'sn'  code:'wo-SN'  prefix:'wo'  en:'Wolof'  nation:'塞内加尔'  lang:'沃洛夫语'
cc:'so'  code:'ar-SA'  prefix:'ar'  en:'Arabic'  nation:'索马里'  lang:'阿拉伯语'
cc:'sr'  code:'nl-NL'  prefix:'nl'  en:'Dutch'  nation:'苏里南'  lang:'荷兰语'
cc:'ss'  code:'en-US'  prefix:'en'  en:'English'  nation:'南苏丹'  lang:'英语'
cc:'st'  code:'en-US'  prefix:'en'  en:'English'  nation:'圣多美和普林西比'  lang:'英语'
cc:'sv'  code:'es-SV'  prefix:'es'  en:'Spanish'  nation:'萨尔瓦多'  lang:'西班牙语'
cc:'sy'  code:'ar-SY'  prefix:'ar'  en:'Arabic'  nation:'叙利亚'  lang:'阿拉伯语'
cc:'sz'  code:'en-US'  prefix:'en'  en:'English'  nation:'斯威士兰'  lang:'英语'
cc:'tc'  code:'en-US'  prefix:'en'  en:'English'  nation:'特克斯和凯科斯群岛'  lang:'英语'
cc:'tg'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'多哥'  lang:'法语'
cc:'td'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'乍得'  lang:'法语'
cc:'td'  code:'ar-SA'  prefix:'ar'  en:'Arabic'  nation:'乍得'  lang:'阿拉伯语'
cc:'th'  code:'th-TH'  prefix:'ta'  en:'Thai'  nation:'泰国'  lang:'泰语'
cc:'tk'  code:'en-US'  prefix:'en'  en:'English'  nation:'托克劳'  lang:'英语'
cc:'tl'  code:'pt-PT'  prefix:'pt'  en:'Portuguese'  nation:'东帝汶'  lang:'葡萄牙语'
cc:'tn'  code:'ar-TN'  prefix:'ar'  en:'Arabic'  nation:'突尼斯'  lang:'阿拉伯语'
cc:'tr'  code:'tr-TR'  prefix:'tr'  en:'Turkish'  nation:'土耳其'  lang:'土耳其语'
cc:'to'  code:'en-US'  prefix:'en'  en:'English'  nation:'汤加'  lang:'英语'
cc:'tz'  code:'sw-KE'  prefix:'sw'  en:'Swah Greek' nation:'坦桑尼亚'  lang:'斯瓦希里语'
cc:'tz'  code:'en-US'  prefix:'en'  en:'English'  nation:'坦桑尼亚'  lang:'英语'
cc:'ua'  code:'uk-UA'  prefix:'uk'  en:'Ukrainian'  nation:'乌克兰'  lang:'乌克兰语'
cc:'uy'  code:'es-UY'  prefix:'es'  en:'Spanish'  nation:'乌拉圭'  lang:'西班牙语'
cc:'ug'  code:'sw-KE'  prefix:'sw'  en:'Swah Greek' nation:'乌干达'  lang:'斯瓦希里语'
cc:'ug'  code:'en-US'  prefix:'en'  en:'English'  nation:'乌干达'  lang:'英语'
cc:'us'  code:'en-US'  prefix:'en'  en:'English'  nation:'美国'  lang:'英语'
cc:'va'  code:'it-IT'  prefix:'it'  en:'Italian'  nation:'梵蒂冈'  lang:'意大利语'
cc:'vi'  code:'en-US'  prefix:'en'  en:'English'  nation:'美属维尔京群岛'  lang:'英语'
cc:'ve'  code:'es-VE'  prefix:'es'  en:'Spanish'  nation:'委内瑞拉'  lang:'西班牙语'
cc:'ws'  code:'en-US'  prefix:'en'  en:'English'  nation:'萨摩亚'  lang:'英语'
cc:'vn'  code:'vi-VN'  prefix:'vi'  en:'Vietnamese'  nation:'越南'  lang:'越南语'
cc:'vg'  code:'en-GB'  prefix:'en'  en:'English'  nation:'英属维尔京群岛'  lang:'英语'
cc:'yt'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'马约特'  lang:'法语'
cc:'ye'  code:'ar-YE'  prefix:'ar'  en:'Arabic'  nation:'也门'  lang:'阿拉伯语'
cc:'wf'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'瓦利斯和富图纳'  lang:'法语'
cc:'zw'  code:'en-ZW'  prefix:'en'  en:'English'  nation:'津巴布韦'  lang:'英语'
cc:'za'  code:'nso-ZA'  prefix:'nso'  en:'Basotho'  nation:'南非'  lang:'巴索托语'
cc:'zm'  code:'en-US'  prefix:'en'  en:'English'  nation:'赞比亚'  lang:'英语'
cc:'cn'  code:'zh-CN'  prefix:'zh'  en:'Chinese'  nation:'中国内地'  lang:'中文'
cc:'cd'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'刚果（金）'  lang:'法语'
cc:'mz'  code:'pt-PT'  prefix:'pt'  en:'Portuguese'  nation:'莫桑比克'  lang:'葡萄牙语'
cc:'cg'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'刚果（布）'  lang:'法语'
cc:'gg'  code:'en-US'  prefix:'en'  en:'English'  nation:'根西岛'  lang:'英语'
cc:'gm'  code:'en-US'  prefix:'en'  en:'English'  nation:'冈比亚'  lang:'英语'
cc:'mp'  code:'en-US'  prefix:'en'  en:'English'  nation:'北马里亚纳群岛'  lang:'英语'
cc:'et'  code:'am-ET'  prefix:'am'  en:'Amharic'  nation:'埃塞俄比亚'  lang:'阿姆哈拉语'
cc:'tf'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'法属南部领地'  lang:'法语'
cc:'vu'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'瓦努阿图'  lang:'法语'
cc:'vu'  code:'en-US'  prefix:'en'  en:'English'  nation:'瓦努阿图'  lang:'英语'
cc:'nc'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'新喀里多尼亚'  lang:'法语'
cc:'um'  code:'en-US'  prefix:'en'  en:'English'  nation:'美国本土外小岛屿'  lang:'英语'
cc:'nu'  code:'en-US'  prefix:'en'  en:'English'  nation:'纽埃'  lang:'英语'
cc:'tt'  code:'en-TT'  prefix:'en'  en:'English'  nation:'特立尼达和多巴哥'  lang:'英语'
cc:'vc'  code:'en-US'  prefix:'en'  en:'English'  nation:'圣文森特和格林纳丁斯'  lang:'英语'
cc:'ck'  code:'en-US'  prefix:'en'  en:'English'  nation:'库克群岛'  lang:'英语'
cc:'uk'  code:'en-GB'  prefix:'en'  en:'English'  nation:'英国'  lang:'英语'
cc:'tv'  code:'en-US'  prefix:'en'  en:'English'  nation:'图瓦卢'  lang:'英语'
cc:'tw'  code:'zh-TW'  prefix:'zh'  en:'Chinese (Traditional)' nation:'中国台湾'  lang:'中文(繁体)'
cc:'nz'  code:'en-NZ'  prefix:'en'  en:'English'  nation:'新西兰'  lang:'英语'
cc:'nz'  code:'mi-NZ'  prefix:'mi'  en:'Maori'  nation:'新西兰'  lang:'毛利语'
cc:'sa'  code:'ar-SA'  prefix:'ar'  en:'Arabic'  nation:'沙特阿拉伯'  lang:'阿拉伯语'
cc:'kr'  code:'ko-KR'  prefix:'ko'  en:'North Korea' nation:'韩国'  lang:'朝鲜语'
cc:'kp'  code:'ko-KR'  prefix:'ko'  en:'North Korea' nation:'朝鲜'  lang:'朝鲜语'
cc:'la'  code:'lo-LA'  prefix:'lo'  en:'Lao'  nation:'老挝'  lang:'老挝语'
cc:'kg'  code:'ky-KG'  prefix:'ky'  en:'Kyrgyz'  nation:'吉尔吉斯斯坦'  lang:'吉尔吉斯语'
cc:'pt'  code:'pt-PT'  prefix:'pt'  en:'Portuguese'  nation:'葡萄牙'  lang:'葡萄牙语'
cc:'kz'  code:'kk-KZ'  prefix:'kk'  en:'Kazakh'  nation:'哈萨克斯坦'  lang:'哈萨克语'
cc:'tj'  code:'tg-Cyrl-TJ'  prefix:'tg'  en:'Tajik Language' nation:'塔吉克斯坦'  lang:'塔吉克语'
cc:'tm'  code:'tk-TM'  prefix:'tk'  en:'Turkmen'  nation:'土库曼斯坦'  lang:'土库曼语'
cc:'uz'  code:'uz-Latn-UZ'  prefix:'uz'  en:'Uzbek'  nation:'乌兹别克斯坦'  lang:'乌兹别克语'
cc:'sh'  code:'en-US'  prefix:'en'  en:'English'  nation:'圣赫勒拿'  lang:'英语'
cc:'pm'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'圣皮埃尔和密克隆'  lang:'法语'
cc:'kn'  code:'en-US'  prefix:'en'  en:'English'  nation:'圣基茨和尼维斯'  lang:'英语'
cc:'lc'  code:'en-US'  prefix:'en'  en:'English'  nation:'圣卢西亚'  lang:'英语'
cc:'lc'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'圣卢西亚'  lang:'法语'
cc:'ci'  code:'fr-FR'  prefix:'fr'  en:'French'  nation:'科特迪瓦'  lang:'法语'
cc:'mu'  code:'en-US'  prefix:'en'  en:'English'  nation:'毛里求斯'  lang:'英语'
cc:'ke'  code:'sw-KE'  prefix:'sw'  en:'Swah Greek' nation:'肯尼亚'  lang:'斯瓦希里语'
cc:'mn'  code:'mn-Mong'  prefix:'mn'  en:'Mongolian'  nation:'蒙古国蒙古'  lang:'蒙古语'
cc:'rw'  code:'rw-RW'  prefix:'rw'  en:'Rwanda'  nation:'卢旺达'  lang:'卢旺达语'

---


## 界面语言

界面语言列表：注意传参时填code，如code:'ar', name:阿拉伯语, nativeName: 'العربية'; 传参时填ar

code:'ar',  name:阿拉伯语,  nativeName: 'العربية';
code:'am',  name:阿姆哈拉语,  nativeName: 'አማርኛ';
code:'et',  name:爱沙尼亚语,  nativeName: 'eesti';
code:'bg',  name:保加利亚语,  nativeName: 'български';
code:'pl',  name:波兰语,  nativeName: 'polski';
code:'fa',  name:波斯语,  nativeName: 'فارسی';
code:'da',  name:丹麦语,  nativeName: 'dansk';
code:'de',  name:德语,  nativeName: 'Deutsch';
code:'de-AT',  name:德语（奥地利）,  nativeName: 'Deutsch (Österreich)';
code:'de-DE',  name:德语（德国）,  nativeName: 'Deutsch (Deutschland)';
code:'de-LI',  name:德语（列支敦士登）,  nativeName: 'Deutsch (Liechtenstein)';
code:'de-CH',  name:德语（瑞士）,  nativeName: 'Deutsch (Schweiz)';
code:'ru',  name:俄语,  nativeName: 'русский';
code:'fr',  name:法语,  nativeName: 'français';
code:'fr-FR',  name:法语（法国）,  nativeName: 'français (France)';
code:'fr-CA',  name:法语（加拿大）,  nativeName: 'français (Canada)';
code:'fr-CH',  name:法语（瑞士）,  nativeName: 'français (Suisse)';
code:'fil',  name:菲律宾语,  nativeName: 'Filipino';
code:'fi',  name:芬兰语,  nativeName: 'suomi';
code:'gu',  name:古吉拉特语,  nativeName: 'ગુજરાતી';
code:'ko',  name:韩语,  nativeName: '한국어';
code:'nl',  name:荷兰语,  nativeName: 'Nederlands';
code:'ca',  name:加泰罗尼亚语,  nativeName: 'català';
code:'cs',  name:捷克语,  nativeName: 'čeština';
code:'kn',  name:卡纳达语,  nativeName: 'ಕನ್ನಡ';
code:'hr',  name:克罗地亚语,  nativeName: 'hrvatski';
code:'lv',  name:拉脱维亚语,  nativeName: 'latviešu';
code:'lt',  name:立陶宛语,  nativeName: 'lietuvių';
code:'ro',  name:罗马尼亚语,  nativeName: 'română';
code:'mr',  name:马拉地语,  nativeName: 'मराठी';
code:'ml',  name:马拉雅拉姆语,  nativeName: 'മലയാളം';
code:'ms',  name:马来语,  nativeName: 'Melayu';
code:'bn',  name:孟加拉语,  nativeName: 'বাংলা';
code:'af',  name:南非荷兰语,  nativeName: 'Afrikaans';
code:'pt',  name:葡萄牙语,  nativeName: 'português';
code:'pt-BR',  name:葡萄牙语（巴西）,  nativeName: 'português (Brasil)';
code:'pt-PT',  name:葡萄牙语（葡萄牙）,  nativeName: 'português (Portugal)';
code:'ja',  name:日语,  nativeName: '日本語';
code:'sv',  name:瑞典语,  nativeName: 'svenska';
code:'sr',  name:塞尔维亚语,  nativeName: 'српски';
code:'nb',  name:书面挪威语,  nativeName: 'norsk bokmål';
code:'sk',  name:斯洛伐克语,  nativeName: 'slovenčina';
code:'sl',  name:斯洛文尼亚语,  nativeName: 'slovenščina';
code:'sw',  name:斯瓦希里语,  nativeName: 'Kiswahili';
code:'te',  name:泰卢固语,  nativeName: 'తెలుగు';
code:'ta',  name:泰米尔语,  nativeName: 'தமிழ்';
code:'th',  name:泰语,  nativeName: 'ไทย';
code:'tr',  name:土耳其语,  nativeName: 'Türkçe';
code:'ur',  name:乌尔都语,  nativeName: 'اردو';
code:'uk',  name:乌克兰语,  nativeName: 'українська';
code:'es',  name:西班牙语,  nativeName: 'español';
code:'es-AR',  name:西班牙语（阿根廷）,  nativeName: 'español (Argentina)';
code:'es-CO',  name:西班牙语（哥伦比亚）,  nativeName: 'español (Colombia)';
code:'es-CR',  name:西班牙语（哥斯达黎加）,  nativeName: 'español (Costa Rica)';
code:'es-HN',  name:西班牙语（洪都拉斯）,  nativeName: 'español (Honduras)';
code:'es-419',  name:西班牙语（拉丁美洲）,  nativeName: 'español (Latinoamérica)';
code:'es-US',  name:西班牙语（美国）,  nativeName: 'español (Estados Unidos)';
code:'es-PE',  name:西班牙语（秘鲁）,  nativeName: 'español (Perú)';
code:'es-MX',  name:西班牙语（墨西哥）,  nativeName: 'español (México)';
code:'es-VE',  name:西班牙语（委内瑞拉）,  nativeName: 'español (Venezuela)';
code:'es-UY',  name:西班牙语（乌拉圭）,  nativeName: 'español (Uruguay)';
code:'es-ES',  name:西班牙语（西班牙）,  nativeName: 'español (España)';
code:'es-CL',  name:西班牙语（智利）,  nativeName: 'español (Chile)';
code:'he',  name:希伯来语,  nativeName: 'עברית';
code:'el',  name:希腊语,  nativeName: 'Ελληνικά';
code:'hu',  name:匈牙利语,  nativeName: 'magyar';
code:'it',  name:意大利语,  nativeName: 'italiano';
code:'it-CH',  name:意大利语（瑞士）,  nativeName: 'italiano (Svizzera)';
code:'it-IT',  name:意大利语（意大利）,  nativeName: 'italiano (Italia)';
code:'hi',  name:印地语,  nativeName: 'हिन्दी';
code:'id',  name:印度尼西亚语,  nativeName: 'Indonesia';
code:'en',  name:英语,  nativeName: 'English';
code:'en-IE',  name:英语（爱尔兰）,  nativeName: 'English (Ireland)';
code:'en-AU',  name:英语（澳大利亚）,  nativeName: 'English (Australia)';
code:'en-CA',  name:英语（加拿大）,  nativeName: 'English (Canada)';
code:'en-US',  name:英语（美国）,  nativeName: 'English (United States)';
code:'en-ZA',  name:英语（南非）,  nativeName: 'English (South Africa)';
code:'en-NZ',  name:英语（新西兰）,  nativeName: 'English (New Zealand)';
code:'en-IN',  name:英语（印度）,  nativeName: 'English (India)';
code:'en-GB-oxendict',  name:英语（英国，《牛津英语词典》拼法）,  nativeName: 'English (United Kingdom, Oxford English Dictionary spelling)';
code:'en-GB',  name:英语（英国）,  nativeName: 'English (United Kingdom)';
code:'vi',  name:越南语,  nativeName: 'Tiếng Việt';
code:'zh-TW',  name:中文（繁体）,  nativeName: '中文（繁體）';
code:'zh-CN',  name:中文（简体）,  nativeName: '中文（简体）';

---


## 字体

Roboto
Segoe UI
Tahoma
Arial
Google Sans
Helvetica
arial
default
sans-serif
serif
cursive
monospace
fantasy
Adobe Devanagari
Agency FB
Algerian
Arial Black
Arial Narrow
Bahnschrift
Bahnschrift Light
Bahnschrift SemiBold
Baskerville Old Face
Bell MT
Berlin Sans FB
Bernard MT Condensed
Blackadder ITC
Bodoni MT
Bodoni MT Black
Bodoni MT Condensed
Book Antiqua
Bookman Old Style
Bookshelf Symbol 7
Bradley Hand ITC
Broadway
Brush Script MT
Calibri
Calibri Light
Californian FB
Calisto MT
Cambria
Cambria Math
Candara
Candara Light
Castellar
Centaur
Century
Century Schoolbook
Century Gothic
Chiller
Colonna MT
Comic Sans MS
Consolas
Constantia
Cooper Black
Copperplate Gothic
Copperplate Gothic Light
Corbel
Corbel Light
Courier
Courier 10 Pitch
Courier New
Curlz MT
DejaVu Sans Mono
DengXian
DengXian Light
Ebrima
Gadugi
Leelawadee UI
Segoe UI Emoji
Segoe UI Historic
Edwardian Script ITC
Elephant
Engravers MT
Felix Titling
Footlight MT Light
Forte
Franklin Gothic Book
Franklin Gothic Heavy
Franklin Gothic Medium
Freestyle Script
French Script MT
Gabriola
Garamond
Georgia
Gigi
Gill Sans MT
Gill Sans MT Condensed
Goudy Old Style
Goudy Stout
Haettenschweiler
Harrington
High Tower Text
HoloLens MDL2 Assets
Imprint MT Shadow
Informal Roman
Ink Free
Javanese Text
Jokerman
Juice ITC
Kristen ITC
Kunstler Script
Lucida Bright
Lucida Calligraphy
Lucida Console
Lucida Fax
Lucida Handwriting
Lucida Sans
Lucida Sans Typewriter
Lucida Sans Unicode
MS Gothic
MS Outlook
MS PGothic
MS UI Gothic
MS Reference Sans Serif
MS Reference Specialty
MS Sans Serif
Microsoft Sans Serif
MS Serif
Times
Times New Roman
MT Extra
MV Boli
Magneto
Maiandra GD
Malgun Gothic
Marlett
Matura MT Script Capitals
Microsoft Himalaya
Microsoft JhengHei
Microsoft JhengHei Regular
Microsoft JhengHei Light
Microsoft JhengHei UI
Microsoft JhengHei UI Regular
Microsoft JhengHei UI Light
Microsoft New Tai Lue
Microsoft PhagsPa
Microsoft Tai Le
Microsoft YaHei Light
Microsoft YaHei UI
Microsoft YaHei UI Light
Microsoft Yi Baiti
SimSun-ExtB
MingLiU-ExtB
MingLiU_HKSCS-ExtB
Mistral
Mongolian Baiti
Monotype Corsiva
Myanmar Text
Niagara Engraved
Niagara Solid
Nirmala UI
Noto Serif
Old English Text MT
Onyx
PMingLiU-ExtB
Palace Script MT
Palatino Linotype
Papyrus
Papyrus Condensed
Parchment
Perpetua
Perpetua Titling MT
Playbill
Poor Richard
Pristina
Proxy 1
Proxy 2
Proxy 3
Proxy 4
Proxy 5
Proxy 6
Proxy 7
Proxy 8
Proxy 9
Ravie
Rockwell
Rockwell Condensed
STFangSong
STFangsong
STKaiti
STSong
STXihei
Segoe MDL2 Assets
Segoe Print
Segoe Script
Segoe UI Black
Segoe UI Light
Segoe UI Semibold
Segoe UI Symbol
Showcard Gothic
Shree Devanagari 714
Shree Devanagari 714 Bold
Shree Devanagari 714 Bold Italic
Shree Devanagari 714 Italic
Sitka Banner
Sitka Display
Sitka Heading
Sitka Small
Sitka Subheading
Sitka Text
Snap ITC
Stencil
Sylfaen
Symbol
Tempus Sans ITC
Trebuchet MS
Tw Cen MT
Tw Cen MT Condensed
Verdana
Viner Hand ITC
Vivaldi
Vladimir Script
Webdings
Wide Latin
Wingdings
Wingdings 2
Wingdings 3
Yu Gothic
Yu Gothic Regular
Yu Gothic Light
Yu Gothic Medium
Yu Gothic UI
Yu Gothic UI Regular
Yu Gothic UI Light
Yu Gothic UI Semibold
ZWAdobeF
TTCommons
-apple-system
BlinkMacSystemFont
Helvetica Neue
Noto Sans
Apple Color Emoji
Noto Color Emoji
no-real-font-590
no-real-font-123
sans-serif-thin
ARNO PRO
Arabic Typesetting
Arial Unicode MS
AvantGarde Bk BT
BankGothic Md BT
Batang
Bitstream Vera Sans Mono
Clarendon
EUROSTILE
Franklin Gothic
Futura Bk BT
Futura Md BT
GOTHAM
Gill Sans
HELV
Humanst521 BT
Leelawadee
Letter Gothic
Levenim MT
Menlo
MS Mincho
MYRIAD PRO
Meiryo UI
Microsoft Uighur
Minion Pro
PMingLiU
SCRIPTINA
Serifa
SimHei
Small Fonts
Staccato222 BT
TRAJAN PRO
Vrinda
Impact
Microsoft YaHei
SimSun
Aqua Kana
Aqua Kana Bold
Helvetica LT MM
Keyboard
Times LT MM
Al Bayan
Al Nile
Al Tarikh
American Typewriter
Andale Mono
Apple Braille
Apple Chancery
Apple SD Gothic Neo
Apple Symbols
AppleGothic
AppleMyungjo
AquaKana
Arial Hebrew
Arial Hebrew Scholar
Arial Rounded MT Bold
Athelas
Avenir
Avenir Black
Avenir Black Oblique
Avenir Book
Avenir Heavy
Avenir Light
Avenir Medium
Avenir Next
Avenir Next Condensed
Avenir Next Condensed Demi Bold
Avenir Next Condensed Heavy
Avenir Next Condensed Medium
Avenir Next Condensed Ultra Light
Avenir Next Demi Bold
Avenir Next Heavy
Avenir Next Medium
Avenir Next Ultra Light
Ayuthaya
Baghdad
Bangla MN
Bangla Sangam MN
Baskerville
Bauhaus 93
Beirut
Big Caslon
Bodoni 72
Bodoni 72 Oldstyle
Bodoni 72 Smallcaps
Bodoni Ornaments
Bradley Hand
Britannic Bold
Chalkboard
Chalkboard SE
Chalkduster
Charter
Charter Black
Cochin
Copperplate
Copperplate Gothic Bold
Corsiva Hebrew
DIN Alternate
DIN Condensed
Damascus
DecoType Naskh
Devanagari MT
Devanagari Sangam MN
Didot
Diwan Kufi
Diwan Thuluth
Euphemia UCAS
Eurostile
FangSong
Farah
Farisi
Futura
GB18030 Bitmap
Galvji
Geeza Pro
Geneva
Gill Sans Ultra Bold
Gloucester MT Extra Condensed
Gujarati MT
Gujarati Sangam MN
Gulim
Gurmukhi MN
Gurmukhi MT
Gurmukhi Sangam MN
Heiti SC
Heiti TC
Herculanum
Hiragino Kaku Gothic Pro
Hiragino Kaku Gothic Pro W3
Hiragino Kaku Gothic Pro W6
Hiragino Kaku Gothic ProN
Hiragino Kaku Gothic ProN W3
Hiragino Kaku Gothic ProN W6
Hiragino Kaku Gothic Std
Hiragino Kaku Gothic Std W8
Hiragino Kaku Gothic StdN
Hiragino Kaku Gothic StdN W8
Hiragino Maru Gothic Pro
Hiragino Maru Gothic Pro W4
Hiragino Maru Gothic ProN
Hiragino Maru Gothic ProN W4
Hiragino Mincho Pro
Hiragino Mincho Pro W3
Hiragino Mincho Pro W6
Hiragino Mincho ProN
Hiragino Mincho ProN W3
Hiragino Mincho ProN W6
Hiragino Sans
Hiragino Sans GB
Hiragino Sans GB W3
Hiragino Sans GB W6
Hiragino Sans W0
Hiragino Sans W1
Hiragino Sans W2
Hiragino Sans W3
Hiragino Sans W4
Hiragino Sans W5
Hiragino Sans W6
Hiragino Sans W7
Hiragino Sans W8
Hiragino Sans W9
Hoefler Text
Hoefler Text Ornaments
ITF Devanagari
ITF Devanagari Marathi
InaiMathi
Iowan Old Style
Iowan Old Style Black
KaiTi
Kailasa
Kannada MN
Kannada Sangam MN
Kefa
Khmer MN
Khmer Sangam MN
Kohinoor Bangla
Kohinoor Devanagari
Kohinoor Gujarati
Kohinoor Telugu
Kokonor
Krungthep
KufiStandardGK
Lao MN
Lao Sangam MN
LastResort
Lucida Grande
Luminari
MS PMincho
Malayalam MN
Malayalam Sangam MN
Marion
Marker Felt
Meiryo
MingLiU
MingLiU_HKSCS
Mishafi
Mishafi Gold
Modern No. 20
Monaco
Mshtakan
Muna
Myanmar MN
Myanmar Sangam MN
Nadeem
New Peninim MT
News Gothic MT
Noteworthy
Noto Nastaliq Urdu
Noto Sans Adlam
Noto Sans Armenian
Noto Sans Avestan
Noto Sans Bamum
Noto Sans Bassa Vah
Noto Sans Batak
Noto Sans Bhaiksuki
Noto Sans Brahmi
Noto Sans Buginese
Noto Sans Buhid
Noto Sans Carian
Noto Sans Caucasian Albanian
Noto Sans Chakma
Noto Sans Cham
Noto Sans Coptic
Noto Sans Cuneiform
Noto Sans Cypriot
Noto Sans Duployan
Noto Sans Egyptian Hieroglyphs
Noto Sans Elbasan
Noto Sans Glagolitic
Noto Sans Gothic
Noto Sans Hanunoo
Noto Sans Hatran
Noto Sans Imperial Aramaic
Noto Sans Inscriptional Pahlavi
Noto Sans Inscriptional Parthian
Noto Sans Javanese
Noto Sans Kaithi
Noto Sans Kannada
Noto Sans Kayah Li
Noto Sans Kharoshthi
Noto Sans Khojki
Noto Sans Khudawadi
Noto Sans Lepcha
Noto Sans Limbu
Noto Sans Linear A
Noto Sans Linear B
Noto Sans Lisu
Noto Sans Lycian
Noto Sans Lydian
Noto Sans Mahajani
Noto Sans Mandaic
Noto Sans Manichaean
Noto Sans Marchen
Noto Sans Meetei Mayek
Noto Sans Mende Kikakui
Noto Sans Meroitic
Noto Sans Miao
Noto Sans Modi
Noto Sans Mongolian
Noto Sans Mro
Noto Sans Multani
Noto Sans Myanmar
Noto Sans NKo
Noto Sans Nabataean
Noto Sans New Tai Lue
Noto Sans Newa
Noto Sans Ogham
Noto Sans Ol Chiki
Noto Sans Old Hungarian
Noto Sans Old Italic
Noto Sans Old North Arabian
Noto Sans Old Permic
Noto Sans Old Persian
Noto Sans Old South Arabian
Noto Sans Old Turkic
Noto Sans Oriya
Noto Sans Osage
Noto Sans Osmanya
Noto Sans Pahawh Hmong
Noto Sans Palmyrene
Noto Sans Pau Cin Hau
Noto Sans PhagsPa
Noto Sans Phoenician
Noto Sans Psalter Pahlavi
Noto Sans Rejang
Noto Sans Runic
Noto Sans Samaritan
Noto Sans Saurashtra
Noto Sans Sharada
Noto Sans Shavian
Noto Sans Sora Sompeng
Noto Sans Sundanese
Noto Sans Syloti Nagri
Noto Sans Syriac
Noto Sans Tagalog
Noto Sans Tagbanwa
Noto Sans Tai Le
Noto Sans Tai Tham
Noto Sans Tai Viet
Noto Sans Takri
Noto Sans Thaana
Noto Sans Tifinagh
Noto Sans Tirhuta
Noto Sans Ugaritic
Noto Sans Vai
Noto Sans Warang Citi
Noto Sans Yi
Noto Serif Ahom
Noto Serif Balinese
Noto Serif Myanmar
Optima
Oriya MN
Oriya Sangam MN
PT Mono
PT Sans
PT Sans Caption
PT Sans Narrow
PT Serif
PT Serif Caption
Palatino
Phosphate
PingFang HK
PingFang SC
PingFang TC
Plantagenet Cherokee
Raanana
Rockwell Extra Bold
STIXGeneral
STIXGeneral-Bold
STIXGeneral-BoldItalic
STIXGeneral-Italic
STIXGeneral-Regular
STIXIntegralsD
STIXIntegralsD-Bold
STIXIntegralsD-Regular
STIXIntegralsSm
STIXIntegralsSm-Bold
STIXIntegralsSm-Regular
STIXIntegralsUp
STIXIntegralsUp-Bold
STIXIntegralsUp-Regular
STIXIntegralsUpD
STIXIntegralsUpD-Bold
STIXIntegralsUpD-Regular
STIXIntegralsUpSm
STIXIntegralsUpSm-Bold
STIXIntegralsUpSm-Regular
STIXNonUnicode
STIXNonUnicode-Bold
STIXNonUnicode-BoldItalic
STIXNonUnicode-Italic
STIXNonUnicode-Regular
STIXSizeFiveSym
STIXSizeFiveSym-Regular
STIXSizeFourSym
STIXSizeFourSym-Bold
STIXSizeFourSym-Regular
STIXSizeOneSym
STIXSizeOneSym-Bold
STIXSizeOneSym-Regular
STIXSizeThreeSym
STIXSizeThreeSym-Bold
STIXSizeThreeSym-Regular
STIXSizeTwoSym
STIXSizeTwoSym-Bold
STIXSizeTwoSym-Regular
STIXVariants
STIXVariants-Bold
STIXVariants-Regular
Sana
Sathu
Savoye LET
Seravek
Seravek ExtraLight
Seravek Light
Seravek Medium
SignPainter
SignPainter-HouseScript
Silom
Sinhala MN
Sinhala Sangam MN
Skia
Snell Roundhand
Songti SC
Songti TC
Sukhumvit Set
Superclarendon
Tamil MN
Tamil Sangam MN
Telugu MN
Telugu Sangam MN
Thonburi
Trattatello
Waseem
Zapf Dingbats
Zapfino
Academy Engraved LET
Party LET
Apple Braille Outline 6 Dot
Apple Braille Outline 8 Dot
Apple Braille Pinpoint 6 Dot
Apple Braille Pinpoint 8 Dot
Comic Sans MS Bold
Comic Sans
Caurier Regular
Fixedsys Regular
Gabriola Regular
HoloLens MDL2 Assets Regular
Impact Regular
Javanese Text Regular
Lucida Console Regular
Lucida Sans Unicode Regular
Microsoft Himalaya Regular
Microsoft PhangsPa
Microsoft Sans Serif Regular
Microsoft Yi Baiti Regular
MingLiU_HKSCS-ExtB Regular
MingLiu-ExtB Regular
Modern Regular
Mongolia Baiti Regular
MS Gothic Regular
MS PGothic Regular
MS Sans Serif Regular
MS Serif Regular
MS UI Gothic Regular
MV Boli Regular
Nimarla UI
Myanmar Tet
NSimSun Regular
PMingLiU-ExtB Regular
Roman Regular
Script Regular
Segoe MDL2 Assets Regular
Segoe UI Emoji Regular
Segoe UI Historic Regular
Segoe UI Symbol Regular
SimSun Regular
SimSun-ExtB Regular
Small Fonts Regular
Sylfaen Regular
Symbol Regular
System Bold
Terminal
Webdings Regular
Wingdings Regular
Fixedsys
Leelawadee UI Semilight
Malgun Gothic Semilight
Modern
NSimSun
Nirmala UI Semilight
Roman
Script
Segoe UI Semilight
System
Yu Gothic UI Semilight
Liberation Sans
system-ui
Ubuntu
aakar
Abyssinica SIL
Ani
AnjaliOldLipi
AR PL UKai CN
AR PL UKai HK
AR PL UKai TW
AR PL UKai TW MBE
AR PL UMing CN
AR PL UMing HK
AR PL UMing TW
AR PL UMing TW MBE
C059
Chandas
Chilanka
Liberation Mono
D050000L
DejaVu Sans
DejaVu Serif
Dhurjati
Droid Sans Fallback
Dyuthi
FreeMono
FreeSans
FreeSerif
Gargi
Garuda
Gayathri
Gayathri Thin
Gidugu
Gubbi
Navilu
Gurajada
Jamrul
KacstArt
KacstBook
KacstDigital
KacstFarsi
KacstLetter
KacstNaskh
KacstOffice
KacstPen
KacstPoster
KacstScreen
KacstTitle
KacstDecorative
KacstOne
KacstQurn
KacstTitleL
Kalapi
Kalimati
Karumbi
Keraleeyam
Khmer OS
Khmer OS System
Kinnari
Laksaman
Liberation Sans Narrow
Likhan
LKLUG
Lohit Assamese
Lohit Bengali
Lohit Devanagari
Lohit Gujarati
Lohit Gurmukhi
Lohit Kannada
Lohit Malayalam
Lohit Odia
Lohit Tamil
Lohit Tamil Classical
Lohit Telugu
Loma
Mallanna
Mandali
Manjari
Manjari Thin
Meera
mry_KacstQurn
Nakula
Sahadeva
Nimbus Mono PS
Nimbus Roman
Nimbus Sans
Nimbus Sans Narrow
Norasi
Noto Mono
Noto Sans CJK HK
Noto Sans CJK JP
Noto Sans CJK KR
Noto Sans CJK SC
Noto Sans CJK TC
Noto Sans Mono
Noto Sans Mono CJK HK
Noto Sans Mono CJK JP
Noto Sans Mono CJK KR
Noto Sans Mono CJK SC
Noto Sans Mono CJK TC
Noto Serif CJK JP
Noto Serif CJK KR
Noto Serif CJK SC
Noto Serif CJK TC
NTR
OpenSymbol
ori1Uni
utkal
P052
Padauk
Padauk Book
padmaa
padmaa-Bold.1.1
padmmaa
Pagul
Peddana
Phetsarath OT
Pothana2000
Vemana2000
Purisa
Rachana
RaghuMalayalamSans
Ramabhadra
Ramaraja
Rasa
Yrsa
Rasa Light
Yrsa Light
Rasa Medium
Yrsa Medium
Rasa SemiBold
Yrsa SemiBold
Rekha
Saab
Samanata
Samyak Devanagari
Samyak Gujarati
Samyak Malayalam
Samyak Tamil
Sarai
Sawasdee
Sree Krushnadevaraya
Standard Symbols PS
Suranna
Suravaram
Suruma
Tibetan Machine Uni
Timmana
Tlwg Mono
Tlwg Typewriter
Tlwg Typist
Tlwg Typo
Ubuntu Condensed
Ubuntu Light
Ubuntu Mono
Ubuntu Thin
Umpush
Uroob
URW Bookman
URW Gothic
Waree
Z003

### 操作系统：Windows

Arial
Calibri
Cambria Math
Cambria
Candara
Comic Sans MS
Consolas
Constantia
Corbel
Courier New
Ebrima
Franklin Gothic
Gabriola
Georgia
Impact
Times New Roman
Lucida Console
Lucida Sans Unicode
MS Gothic
MS PGothic
MV Boli
Malgun Gothic
Marlett
Microsoft Himalaya
Microsoft JhengHei
Microsoft New Tai Lue
Microsoft PhagsPa
Microsoft Sans Serif
Microsoft YaHei
Microsoft Yi Baiti
MingLiU-ExtB
Mongolian Baiti
PMingLiU-ExtB
Palatino Linotype
Segoe Print
Segoe Script
Segoe UI Symbol
Segoe UI
SimSun
SimSun-ExtB
Sylfaen
Trebuchet MS
Verdana
Webdings
Gadugi
Javanese Text
Microsoft JhengHei UI
Myanmar Text
Sitka Small
Yu Gothic
MS UI Gothic
Microsoft Tai Le
MingLiU_HKSCS-ExtB
Symbol
Segoe UI Emoji
Bahnschrift


### 操作系统：macOS、iOS

Al Bayan
Al Nile
Al Tarikh
American Typewriter
Andale Mono
Apple Braille
Apple Chancery
Apple Color Emoji
Apple SD Gothic Neo
Apple Symbols
AppleGothic
AppleMyungjo
Arial Black
Arial Hebrew
Arial Narrow
Arial Rounded MT Bold
Arial Unicode MS
Arial
Avenir Next Condensed
Avenir Next
Avenir
Ayuthaya
Baghdad
Bangla MN
Bangla Sangam MN
Baskerville
Beirut
Big Caslon
Bodoni Ornaments
Bradley Hand
Brush Script MT
Chalkboard SE
Chalkboard
Chalkduster
Cochin
Comic Sans MS
Copperplate
Corsiva Hebrew
Courier New
Courier
Damascus
DecoType Naskh
Devanagari MT
Devanagari Sangam MN
Didot
Diwan Kufi
Diwan Thuluth
Euphemia UCAS
Farah
Farisi
Futura
GB18030 Bitmap
Geeza Pro
Geneva
Georgia
Gill Sans
Gujarati MT
Gujarati Sangam MN
Gurmukhi MN
Gurmukhi MT
Gurmukhi Sangam MN
Heiti SC
Helvetica Neue
Helvetica
Herculanum
Hiragino Sans GB
Hiragino Sans
Hoefler Text
ITF Devanagari
Impact
InaiMathi
Kannada MN
Kefa
Khmer MN
Khmer Sangam MN
Kohinoor Bangla
Kohinoor Telugu
Kokonor
Krungthep
KufiStandardGK
Lao MN
Lao Sangam MN
Lucida Grande
Luminari
Marker Felt
Menlo
Microsoft Sans Serif
Mishafi Gold
Monaco
Mshtakan
Muna
Nadeem
New Peninim MT
Noteworthy
Optima
Oriya Sangam MN
PT Mono
PT Sans Caption
PT Sans Narrow
PT Sans
PT Serif Caption
PT Serif
Palatino
Papyrus
Phosphate
PingFang HK
Plantagenet Cherokee
Raanana
STIXGeneral
STIXIntegralsD
STIXIntegralsSm
STIXIntegralsUp
STIXIntegralsUpD
STIXIntegralsUpSm
STIXSizeFiveSym
STIXSizeFourSym
STIXSizeOneSym
STIXSizeThreeSym
STIXSizeTwoSym
STIXVariants
STSong
Sana
Sathu
Savoye LET
SignPainter
Silom
Sinhala Sangam MN
Skia
Snell Roundhand
Songti SC
Sukhumvit Set
Symbol
Tahoma
Tamil Sangam MN
Telugu Sangam MN
Thonburi
Times New Roman
Trattatello
Trebuchet MS
Verdana
Waseem
Zapfino
Charter
DIN Alternate
DIN Condensed
Noto Nastaliq Urdu
Rockwell
Zapf Dingbats
BlinkMacSystemFont
Mishafi
Myanmar MN
Myanmar Sangam MN
Oriya MN
Songti TC
Tamil MN
Telugu MN
Webdings
Wingdings


### 操作系统：Android

Arial
Courier
Courier New
Georgia
Helvetica
Monaco
Palatino
Tahoma
Times
Times New Roman
Verdana
Baskerville


### 操作系统：Linux

serif
cursive
fantasy
sans-serif
Arial
Helvetica
Liberation Sans
monospace
DejaVu Sans Mono
system-ui
Ubuntu
aakar
Abyssinica SIL
Ani
AnjaliOldLipi
AR PL UKai CN
AR PL UKai HK
AR PL UKai TW
AR PL UKai TW MBE
AR PL UMing CN
AR PL UMing HK
AR PL UMing TW
AR PL UMing TW MBE
C059
Chandas
Chilanka
Courier
Courier 10 Pitch
Courier New
Liberation Mono
D050000L
DejaVu Sans
DejaVu Serif
Dhurjati
Droid Sans Fallback
Dyuthi
FreeMono
FreeSans
FreeSerif
Gargi
Garuda
Gayathri
Gayathri Thin
Gidugu
Gubbi
Navilu
Gurajada
Jamrul
KacstArt
KacstBook
KacstDigital
KacstFarsi
KacstLetter
KacstNaskh
KacstOffice
KacstPen
KacstPoster
KacstScreen
KacstTitle
KacstDecorative
KacstOne
KacstQurn
KacstTitleL
Kalapi
Kalimati
Karumbi
Keraleeyam
Khmer OS
Khmer OS System
Kinnari
Laksaman
Liberation Sans Narrow
Likhan
LKLUG
Lohit Assamese
Lohit Bengali
Lohit Devanagari
Lohit Gujarati
Lohit Gurmukhi
Lohit Kannada
Lohit Malayalam
Lohit Odia
Lohit Tamil
Lohit Tamil Classical
Lohit Telugu
Loma
Mallanna
Mandali
Manjari
Manjari Thin
Meera
mry_KacstQurn
Nakula
Sahadeva
Nimbus Mono PS
Nimbus Roman
Nimbus Sans
Nimbus Sans Narrow
Norasi
Noto Color Emoji
Noto Mono
Noto Sans CJK HK
Noto Sans CJK JP
Noto Sans CJK KR
Noto Sans CJK SC
Noto Sans CJK TC
SimHei
Noto Sans Mono
Noto Sans Mono CJK HK
Noto Sans Mono CJK JP
Noto Sans Mono CJK KR
Noto Sans Mono CJK SC
Noto Sans Mono CJK TC
Noto Serif CJK JP
Noto Serif CJK KR
Noto Serif CJK SC
Noto Serif CJK TC
SimSun
NTR
OpenSymbol
ori1Uni
utkal
P052
Padauk
Padauk Book
padmaa
padmaa-Bold.1.1
padmmaa
Pagul
Peddana
Phetsarath OT
Pothana2000
Vemana2000
Purisa
Rachana
RaghuMalayalamSans
Ramabhadra
Ramaraja
Rasa
Yrsa
Rasa Light
Yrsa Light
Rasa Medium
Yrsa Medium
Rasa SemiBold
Yrsa SemiBold
Rekha
Saab
Samanata
Samyak Devanagari
Samyak Gujarati
Samyak Malayalam
Samyak Tamil
Sarai
Sawasdee
Sree Krushnadevaraya
Standard Symbols PS
Suranna
Suravaram
Suruma
Tibetan Machine Uni
Timmana
Tlwg Mono
Tlwg Typewriter
Tlwg Typist
Tlwg Typo
Ubuntu Condensed
Ubuntu Light
Ubuntu Mono
Ubuntu Thin
Umpush
Uroob
URW Bookman
URW Gothic
Waree
Z003


---


## 脚本样例

脚本代码的样例，这里提供了python、Javascript和Java的编写样本

查看更多样例：

https://github.com/AdsPower/localAPI

### Chrome 脚本样例

*该样本在selenium版本3.141.0测试通过

import requests,time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
import sys
ads_id = "XXX"
apiKey = "your_api_key_here"  # 定义 API Key 作为 token
open_url = "http://local.adspower.net:50325/api/v1/browser/start?user_id=" + ads_id
close_url = "http://local.adspower.net:50325/api/v1/browser/stop?user_id=" + ads_id
headers = {
    'Authorization': f'Bearer {apiKey}'
}
resp = requests.get(open_url, headers=headers).json()
if resp["code"] != 0:
    print(resp["msg"])
    print("please check ads_id")
    sys.exit()
chrome_driver = resp["data"]["webdriver"]
chrome_options = Options()
chrome_options.add_experimental_option("debuggerAddress", resp["data"]["ws"]["selenium"])
driver = webdriver.Chrome(chrome_driver, options=chrome_options)
print(driver.title)
driver.get("https://www.browserscan.net/")
time.sleep(5)
driver.quit()
requests.get(close_url, headers=headers)

*该样本在selenium版本4.18.1测试通过

import requests,time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
import sys
ads_id = "xxx"
apiKey = "your_api_key_here"  # 定义 API Key 作为 token
open_url = "http://local.adspower.com:50325/api/v1/browser/start?user_id=" + ads_id
close_url = "http://local.adspower.com:50325/api/v1/browser/stop?user_id=" + ads_id
headers = {
    'Authorization': f'Bearer {apiKey}'
}
resp = requests.get(open_url, headers=headers).json()
print(resp)
if resp["code"] != 0:
    print(resp["msg"])
    print("please check ads_id")
    sys.exit()
chrome_driver = resp["data"]["webdriver"]
service = Service(executable_path=chrome_driver)
chrome_options = Options()
chrome_options.add_experimental_option("debuggerAddress", resp["data"]["ws"]["selenium"])
driver = webdriver.Chrome(service=service, options=chrome_options)
print(driver.title)
driver.get("https://www.browserscan.net/")
time.sleep(5)
driver.quit()
requests.get(close_url, headers=headers)

import httpx
from playwright.sync_api import sync_playwright
LOCAL_API_BASE = "http://127.0.0.1:50325"
Browser_ID = "XXX"
apiKey = "your_api_key_here"  # 定义 API Key 作为 token
headers = {
    'Authorization': f'Bearer {apiKey}'
}
response = httpx.post(f"{LOCAL_API_BASE}/api/v2/browser-profile/start", 
                     headers=headers,
                     json={
                         "profile_id": Browser_ID,
                         "last_opened_tabs": "0",
                         "proxy_detection": "0",
                     })
if response.status_code == 200:
    data = response.json()
    print(data['data']['ws']['puppeteer'])
    with sync_playwright() as playwright:
        browser = playwright.chromium.connect_over_cdp(data['data']['ws']['puppeteer'])
        defaultContext = browser.contexts[0]
        page = defaultContext.pages[0]
        page.goto("https://www.browserscan.net")
        print(page.title())
        page.wait_for_timeout(10000)
        browser.close()

const axios = require('axios');
const puppeteer = require('puppeteer-core');
const apiKey = 'your_api_key_here'; // 定义 API Key 作为 token
axios.get('http://local.adspower.net:50325/api/v1/browser/start?user_id=XXX', {
  headers: {
    'Authorization': `Bearer ${apiKey}`
  }
}).then(async (res) => {
  console.log(res.data);
  if(res.data.code === 0 && res.data.data.ws && res.data.data.ws.puppeteer) {
    try{
      const browser = await puppeteer.connect(
        {browserWSEndpoint: res.data.data.ws.puppeteer, defaultViewport:null});
        const page = await browser.newPage();
        await page.goto('https://www.adspower.io');
        await page.screenshot({ path: './adspower.png' });
        await browser.close();
    } catch(err){
        console.log(err.message);
    }
  }
}).catch((err) => {
    console.log(err)
})

const axios = require('axios');
const { chromium } = require('playwright');
const apiKey = 'your_api_key_here'; // 定义 API Key 作为 token
axios.get('http://local.adspower.net:50325/api/v1/browser/start?user_id=xxx', {
    headers: {
        'Authorization': `Bearer ${apiKey}`
    }
}).then(async (res) => {
    console.log(res.data);
    if (res.data.code === 0 && res.data.data.ws && res.data.data.ws.puppeteer) {
        try {
            const browser = await chromium.connectOverCDP(res.data.data.ws.puppeteer);
            const defaultContext = browser.contexts()[0];
            // const page = defaultContext.pages()[0];
            const page = await defaultContext.newPage();
            await page.goto('https://www.browserscan.net');
            // await browser.close();
        } catch (err) {
            console.log(err.message);
        }
    }
}).catch((err) => {
    console.log(err)
});

import org.openqa.selenium.WebDriver;
import org.openqa.selenium.chrome.ChromeDriver;
import org.openqa.selenium.chrome.ChromeOptions;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.URI;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
public class AdsDemo {
    WebDriver driver;
    private String apiKey = "your_api_key_here"; // 定义 API Key 作为 token
    private String adsId = "xxxx";
    private WebDriver getDriver() {
        try {
            // 构建启动浏览器的 URL
            String openUrl = "http://local.adspower.net:50325/api/v1/browser/start?user_id=" + adsId;
            // 发送 HTTP GET 请求，带 Authorization Bearer Token
            JsonObject result = makeHttpRequest(openUrl);
            // 检查响应状态
            if (result.get("code").getAsInt() != 0) {
                System.out.println("Error: " + result.get("msg").getAsString());
                System.out.println("Please check ads_id");
                return null;
            }
            // 获取返回的数据
            JsonObject data = result.getAsJsonObject("data");
            String chromeDriver = data.get("webdriver").getAsString();
            String debuggerAddress = data.getAsJsonObject("ws").get("selenium").getAsString();
            // 设置 webdriver 路径
            System.setProperty("webdriver.chrome.driver", chromeDriver);
            // 配置 Chrome 选项
            ChromeOptions options = new ChromeOptions();
            options.setExperimentalOption("debuggerAddress", debuggerAddress);
            // 创建 WebDriver 实例
            driver = new ChromeDriver(options);
            driver.get("https://www.browserscan.net/");
            return driver;
        } catch (Exception e) {
            e.printStackTrace();
            return null;
        }
    }
    private JsonObject makeHttpRequest(String url) throws Exception {
        // 创建 HTTP 客户端
        HttpClient client = HttpClient.newHttpClient();
        // 构建请求，添加 Authorization Bearer Token header
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .header("Authorization", "Bearer " + apiKey)
                .GET()
                .build();
        // 发送请求并获取响应
        HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
        // 解析 JSON 响应
        return JsonParser.parseString(response.body()).getAsJsonObject();
    }
    public void closeBrowser() {
        try {
            if (driver != null) {
                driver.quit();
            }
            // 关闭浏览器的 API 请求
            String closeUrl = "http://local.adspower.net:50325/api/v1/browser/stop?user_id=" + adsId;
            makeHttpRequest(closeUrl);
        } catch (Exception e) {
            e.printStackTrace();
        }
    }
    public static void main(String[] args) {
        AdsDemo demo = new AdsDemo();
        WebDriver driver = demo.getDriver();
        if (driver != null) {
            System.out.println("Browser started successfully!");
            System.out.println("Title: " + driver.getTitle());
            // 等待用户输入后关闭
            System.out.println("Press Enter to close browser...");
            try {
                System.in.read();
            } catch (Exception e) {
                e.printStackTrace();
            }
            demo.closeBrowser();
        }
    }
}


### Firefox 脚本样例

*需升级 Patch 2.6.9.4 及以上，且firefox 123 及以上内核

*该样本在selenium版本4.18.1测试通过

import requests,time
from selenium import webdriver
from selenium.webdriver.firefox.service import Service
import sys
ads_id = "xxx"
apiKey = "your_api_key_here"  # 定义 API Key 作为 token
open_url = "http://local.adspower.com:50325/api/v1/browser/start?user_id=" + ads_id
close_url = "http://local.adspower.com:50325/api/v1/browser/stop?user_id=" + ads_id
headers = {
    'Authorization': f'Bearer {apiKey}'
}
resp = requests.get(open_url, headers=headers).json()
print(resp)
if resp["code"] != 0:
    print(resp["msg"])
    print("please check ads_id")
    sys.exit()
firefox_driver = resp["data"]["webdriver"]
port = resp["data"]["marionette_port"]
#driver 实际路径
firefox_services = Service(executable_path=firefox_driver, service_args=['--marionette-port', port, '--connect-existing'])
driver = webdriver.Firefox(service=firefox_services)
driver.get('https://www.browserscan.net')
input("Press Enter to exit...")


---

