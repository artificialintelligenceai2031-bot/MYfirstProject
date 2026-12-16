/** Vector animation in a 540 × 960 portrait artboard. One frame at a time for low memory. */
import { Resvg } from '@resvg/resvg-js'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import fs from 'node:fs'

const {sin,cos,PI}=Math
const seq=(n,f)=>Array.from({length:n},(_,i)=>f(i)).join('')
const gradient=(id,colors,linear=false,coords='')=>{
 const tag=linear?'linearGradient':'radialGradient'
 return `<${tag} id="${id}" ${coords||(linear?'x2="0" y2="1"':'cx=".33" cy=".22" r=".8"')}>`+
 colors.map((c,i)=>`<stop offset="${i/(colors.length-1)}" stop-color="#${c.slice(0,6)}" stop-opacity="${c.length===8?parseInt(c.slice(6),16)/255:1}"/>`).join('')+`</${tag}>`
}
const ink=c=>c.startsWith('#')?c:'url(#'+c+')'
const box=(x,y,w,h,r,c)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${ink(c)}"/>`
const oval=(x,y,r,c,h=r)=>`<ellipse cx="${x}" cy="${y}" rx="${r}" ry="${h}" fill="${ink(c)}"/>`
const path=(d,c)=>`<path d="${d}" fill="${ink(c)}"/>`
const line=(d,c,w)=>`<path d="${d}" stroke="${ink(c)}" stroke-width="${w}" fill="none" stroke-linecap="round"/>`
const group=(x,y,s,a,body,opacity=1)=>`<g opacity="${opacity}" transform="translate(${x} ${y}) rotate(${a}) scale(${s})">${body}</g>`
const shine=(x,y,s,col='#fff')=>group(x,y,s,0,path('M0 -14 Q1 -1 11 0 Q1 1 0 14 Q-1 1 -11 0 Q-1 -1 0 -14',col))
const clamp=x=>Math.max(0,Math.min(1,x))
const ease=x=>(1-cos(PI*clamp(x)))/2
const gradients={
 space:'11154c 282382 4740b8 7664e7 fea1be',light:'ffffff fffaff eafaff b7d1fa 677bc1',
 sun:'fffad5 ffd95b ffad26 ff6524',moon:'ffffff f2f6ff c5d8fc 849bd5 514d99',
 sea:'67ffed 1eb9ee 066fce 213fb7 292674',sky:'299efb 72dbff adf2ff ffeab0 ffcf87',
 mint:'affff8 49efd6 14c2a9 047e8e',glass:'7766d8 47449c 161947 131841 3867a5',
 ocean:'a0fff8 38dcfb 2584fa 3742bd',violet:'ffc5fd d385ff 9465ef 5435be',
 pink:'ffe7e5 ffaba2 ff6986 c42466',blue:'dcfcff 83dbff 469ff4 2445ae',
 green:'cbff65 80d638 1dac5a 03746d',orange:'ffee86 ffad28 f66028 c1322a',
 glow:'fbe4ffcc a4ddff66 8686fe00',fog:'f5b6ff99 ab86ff55 d04cff00',gold:'fff6c3bb ffea6922 ffe84600'
}
const defs=Object.entries(gradients).map(([id,palette])=>gradient(id,palette.split(' '),['space','sea','sky'].includes(id),['glow','fog','gold'].includes(id)?'cx=".5" cy=".5" r=".5"':'')).join('')
const pibu=fs.readFileSync('../../design-assets/pibu.svg','utf8')
const pibuDefs=pibu.split('<defs>')[1].split('</defs>')[0].replaceAll('mint','pibuMint').replaceAll('sun','pibuSun')
const head=pibu.split('<g fill="url(#mint)">')[1].split('<path')[2]
const face=('<path'+head+'<path'+pibu.split('<g fill="url(#mint)">')[1].split('<path').slice(3).join('<path').split('</svg>')[0])
 .replace(/<path d="M319[^>]+>/, '').replace('</g>','').replaceAll('sun','pibuSun')
function stars(t){
 return seq(175,i=>{
  const x=540*(.5+.499*sin(i*56.278)), y=(i*323.4+940-t*(2+i%7)+960)%960
  const size=(1+cos(i*.7+t*2)*.44)*(1+i%5*.43)
  return i%13===0 ? oval(x,y,26,'gold')+shine(x,y,size*.5,'#ffeb91') : oval(x,y,size*.64,'#ffffff')
 })
}
function lunar(x,y,s,a){
 return group(x,y,s,a,oval(0,0,141,'glow')+oval(0,0,100,'moon')+
 [[-36,-51,25],[0,-6,9],[-20,46,29],[-73,4,14],[45,-31,18],[49,15,11],[67,34,4],[25,57,7],[6,-46,5]].map(([x,y,r])=>
 group(x,y,1,0,oval(0,3,r,'#e6f3ff',r*.83)+oval(0,0,r,'#818dcb',r*.83)+oval(1,3,r*.9,'#a3b6e2',r*.71),.72)).join(''))
}
function ringed(t){
 return group(410+8*cos(t),162+9*sin(.8*t),1,-24,
 oval(0,0,128,'fog')+oval(0,0,67,'sun')+
 line('M-57 -29Q0 -7 56 -30','#ffae42',9)+line('M-63 -17Q0 8 62 -18','#ffcd55',5)+
 line('M-41 40Q0 53 40 41','#fc792c',7)+
 line('M-63 -16C-184 8 -63 29 37 22C137 16 146 -4 63 -16','#ffb547',13)+
 line('M-63 -17C-184 7 -63 28 37 21C137 15 146 -5 63 -17','#fff1a5',7)+
 line('M-63 -24C-210 9 -94 40 41 32C163 25 164 -8 63 -22','#ffddb6',2))
}
function astronaut(t){
 const wave=sin(4*t)*14
 const arm=group(88,95,1,10+wave,
  line('M-9 0 Q43 35 72 -37','#51559f',59)+
  line('M-9 -5 Q43 30 72 -42','light',56)+
  group(72,-42,1,27,box(-30,-8,61,17,7,'sun')+box(-29,-17,58,14,6,'#304379')+
    oval(0,-36,33,'light',32)+oval(-28,-36,13,'light',18)+oval(3,-54,26,'light',24)))
 const boots=seq(2,i=>group(i?45:-44,171,1,(i?-23:21)+12*sin(1.7*t+3*i),
  box(-30,-19,60,93,26,'light')+box(-31,32,62,14,6,'sun')+box(-36,47,74,49,20,'light')+box(-35,77,72,19,9,'#384889')))
 return group(0,0,1,-13+sin(t)*5,
 box(-99,11,204,162,34,'#44579e')+box(-105,20,205,122,24,'blue')+arm+
 group(-76,104,1,30+12*sin(1.8*t),box(-34,-18,60,100,30,'light')+box(-36,51,64,22,6,'#364579')+oval(-4,90,33,'light',35)+oval(21,78,13,'light',17))+
 boots+box(-82,57,164,148,59,'light')+box(-75,149,150,19,7,'#6673a3')+
 box(-44,109,88,64,12,'#485786')+box(-39,108,78,57,10,'#fafbff')+box(-29,118,58,17,5,'mint')+oval(-20,149,8,'pink')+oval(1,149,8,'sun')+oval(22,149,8,'blue')+
 group(0,-26,1,2*sin(t),
 oval(0,6,157,'light',149)+oval(0,7,144,'#39477c',132)+
 box(-166,-27,34,81,16,'sun')+box(132,-27,34,81,16,'sun')+
 box(-173,-22,20,69,10,'light')+box(153,-22,20,69,10,'light')+
 oval(0,2,139,'glass',129)+
 group(-137,-139,.70,0,'<g fill="url(#pibuMint)">'+face+'</g>')+
 path('M-119 -24Q-79 -121 29 -106Q-69 -132 -119 -24','#ffffff')+
 group(0,0,1,0,line('M-105 -33 Q-92 -66 -65 -74','#fff',13)+
 line('M90 71 Q109 54 111 29','#e3f8ff',7),.5)))
}
function space(t){
 const pass=ease((t-4)/4), sunset=ease((t-11)/3)
 const earth=group(287,1053-88*pass,1,-7+t*2,oval(0,0,373,'glow')+oval(0,0,337,'#b8ffff')+
 oval(0,0,330,'ocean')+
 path('M-241 -216Q-131 -333 -36 -315Q2 -290 -59 -287Q-93 -244 -142 -254Q-136 -219 -192 -210Q-223 -195 -241 -216','mint')+
 path('M90 -308Q226 -267 280 -154L191 -157L155 -199L81 -216L41 -267Z','mint')+
 line('M-102 -267Q-29 -300 21 -283M-164 -181Q-47 -234 72 -211M153 -238L121 -253','#e6ffff',12))
 const orbit=sin(t*.35)
 return box(0,0,540,960,0,'space')+
 group(80,345,1,-49,oval(0,0,500,'fog',170))+
 group(405,411,1,-50,oval(0,0,580,'fog',140))+
 stars(t)+seq(3,i=>group((t*38+i*397)%977-260,130+i*177+((t*38+i*397)%977)*.15,1,9,
 path('M0 0L-127 -3L0 4Z','#ffffff55')+oval(0,1,4,'#fff')))+
 group(0,-340*pass,1,0,ringed(t))+
 group(435, -121+293*sunset,1,0,oval(0,0,233,'gold')+oval(0,0,72,'sun')+
 seq(12,i=>group(0,0,1,i*30+t*7,line('M0 89L0 103','#ffdb40',7))))+
 earth+
 lunar(16+145*pass+orbit*31,209+186*pass,1.21+pass*.1,t*3)+
 group(268+125*pass+sin(1.2*t)*13,415+70*pass+sin(1.6*t)*16,1.00-.35*pass,0,astronaut(t))+
 shine(468,336+sin(t)*12,1.45,'#fff698')+shine(66,584,1.1,'#ffdb69')+shine(183,179,1.24)
}
const scenes={moon:space,whale,rainbow,bee,balloons,garden}
function smile(x,y,s=1){
 return group(x,y,s,0,oval(-56,9,14,'#ff9699',8)+oval(56,9,14,'#ff9699',8)+
 seq(2,i=>oval(i?41:-41,-9,12,'eye',16)+oval(i?38:-44,-14,4,'#fff'))+
 line('M-15 7Q0 26 15 7','#23334a',6))
}
function cloud(x,y,s){
 return group(x,y,s,0,box(-123,-20,246,59,30,'#fff')+oval(-50,-15,42,'#fff')+oval(11,-32,65,'#fff')+oval(65,-7,41,'#fff'))
}
function day(t){
 return box(0,0,540,960,0,'sky')+oval(373,175,170,'gold')+oval(373,175,75,'sun')+
 seq(5,i=>cloud((110+i*348+t*9)%1000-180,202+i*94,.5+i*.11))+
 oval(455,873,458,'green',234)+oval(-40,870,466,'green',189)+oval(258,979,551,'green',227)
}
function whale(t){
 return box(0,0,540,960,0,'sea')+
 seq(8,i=>group(i*88+64,0,1,17+sin(t+i)*3,path('M-22 0L-110 760L104 760L12 0','#ffffff11')))+
 seq(30,i=>group((76*i)%540,960-((135*i+t*57)%960),.6+sin(i)*.4,0,oval(0,0,13,'#dbffff77')+oval(-4,-6,4,'#fff')))+
 seq(18,i=>group(i*34,930,1,-15+sin(t+i)*12,path('M0 0Q-85 -128 0 -283Q45 -89 0 0',i%2?'mint':'violet')))+
 group(241+sin(t)*19,470+sin(1.95*t)*14,1,-5*cos(t),
 group(134,7,1,sin(t*2)*22,
 path('M-70 -45Q68 86 94 -55Q97 -113 56 -105Q51 -65 91 -55Q159 -123 155 -78Q153 -43 110 -40Q61 119 -75 83Z','blue'))+
 oval(-11,11,162,'blue',127)+path('M-170 35Q-54 89 144 34C105 182 -135 159 -170 35','light')+
 seq(4,i=>line(`M${-131+i*37} 61q8 32 44 51`,'#a8c9eb',4))+
 group(63,26,1,13*sin(2*t),path('M0 0C104 -21 113 66 97 72Q29 67 0 0','blue'))+
 oval(-89,-10,18,'eye',21)+oval(-94,-19,6,'#fff')+oval(-65,13,21,'#ffa8ab',11)+
 line('M-166 34Q-137 53 -105 21','#27344e',7)+line('M-113 16L-100 26','#27344e',6)+
 group(0,0,1,0,line('M-111 -62Q-74 -96 -24 -92','#efffff',11),.7))+
 seq(4,i=>group(304+i*58,360-(t*81+i*57)%280,1,9+sin(i+t)*16,
 line('M0 0V-44L24 -49','#fff',8)+oval(-9,0,14,'#fff',10)))
}
function flower(x,y,s,a){
 return group(x,y,s,a,seq(14,i=>group(0,0,1,i*360/14,oval(0,-63,21,'sun',43)))+
 oval(0,0,55,'orange')+smile(0,1,.72))
}
function bee(t){
 const wing=sin(t*21)
 return day(t)+seq(6,i=>flower(i*110,673+sin(i*4)*54,.62+i%2*.25,9*sin(t+i)))+
 group(277+109*sin(t*.81),456+sin(t*2)*23+64*sin(t*.84),1-.17*sin(t*.41),9*cos(t*2),
 group(11,-61,1,29+18*wing,oval(0,-77,50,'#ecffff',92)+oval(0,-80,43,'blue',78))+
 group(-7,-61,1,-29-18*wing,oval(0,-77,50,'#ecffff',92)+oval(0,-80,43,'light',78))+
 oval(33,0,138,'sun',102)+path('M40 -101Q116 -10 42 101L91 93Q158 -6 87 -94Z','#45303b')+
 path('M127 -73Q166 0 127 73Q222 0 127 -73','#45303b')+
 line('M-81 -56Q-70 -117 -125 -144M-57 -63Q-25 -123 -35 -147','#47334b',8)+oval(-125,-144,13,'#47334b')+oval(-35,-147,13,'#47334b')+
 oval(-74,0,103,'sun')+smile(-85,9,1.19)+line('M-146 -44Q-138 -61 -118 -68','#fff4af',9)+
 seq(9,i=>oval(-12+i*10,90+sin(i)*13,7*ease((t-6)/3),'orange')))+
 seq(6,i=>shine(36+i*88,326+sin(i*7+t)*108,.82,'#fff699'))
}
function rainbow(t){
 const colors=['#ff526c','#ff9020','#ffe340','#45df92','#53baff','#8565f8','#c285fe']
 return day(t)+seq(22,i=>group(i*27,((i*83+t*143)%711),.6,16,path('M0 0 Q-22 39 0 39 Q22 39 0 0','blue')))+
 group(270,530,1,0,seq(7,i=>{
  const r=211-i*17
  return line('M-'+r+' 0 A'+r+' '+r+' 0 0 1 '+r+' 0',colors[i],19)
 }),1-ease(t/5)+ease((t-10)/4))+
 cloud(95,556,.87)+smile(95,545,.87)+cloud(445,556,.87)+smile(445,545,.87)+
 seq(9,i=>shine(28+i*61,380+sin(i*2.4+t)*103,.85))+
 group(271,388,ease((t-2)/3)*(1-ease((t-10)/3)),0,
 path('M0 -178C-80 -64 -150 40 -94 120C-55 183 55 183 94 120C150 40 80 -64 0 -178','blue')+
 line('M275 -286L56 -83L-102 24L80 127','#fffbb8',9)+
 seq(7,i=>line(`M80 127L314 ${164+i*31}`,colors[i],8)))
}
function balloons(t){
 return day(t)+['pink','blue','sun'].map((c,i)=>{
 const y=470+sin(t*2+i*44)*19-(i===1?114:0)+800*(1-ease((t-2-i*4)/2))
 return group(105+168*i+sin(i+t)*19,y,1,sin(t*1.5+i)*9,
 line('M0 109q-54 91 0 185t0 198','#fff',4)+path('M0 117L-14 137H14Z',c)+
 oval(0,0,89,c,120)+line('M-60 -42Q-51 -77 -24 -86','#fff',9)+smile(0,8,.96))
 }).join('')
}
function garden(t){
 const growth=ease((t-5)/10)
 return day(t)+box(0,690,540,270,0,'#834124')+oval(270,737,40,'orange',24)+
 group(270,738,ease((t-7)/6),0,line('M0 0Q-31 94 -5 190M-13 68L-96 150M-13 97L65 135','#ffdf99',9))+
 group(270,703,growth,sin(t)*3,line('M0 0V-274','green',22)+
 path('M0 -65Q-171 -14 -174 -194Q-45 -222 0 -65','green')+
 path('M0 -99Q144 -56 171 -223Q24 -234 0 -99','green')+
 flower(0,-282,.34+1.04*ease((t-14)/3),4*sin(t)))
}
function frame(key,t){
 const svg=`<svg xmlns="http://www.w3.org/2000/svg" width="540" height="960"><defs>${defs+pibuDefs}</defs>${scenes[key](t)}</svg>`
 return new Resvg(svg).render().asPng()
}
async function encode(key){
 const cover=key==='garden'?18:key==='balloons'?16:0
 const jpg=spawn('ffmpeg',['-loglevel','error','-y','-i','-','-q:v','2','../'+key+'.jpg'],{stdio:['pipe','inherit','inherit']})
 jpg.stdin.end(frame(key,cover))
 if((await once(jpg,'exit'))[0])throw Error(key)
 if(process.env.POSTER)return
 const fps=20
 const proc=spawn('ffmpeg',['-loglevel','error','-y','-framerate',String(fps),'-i','-','-i',key+'.wav','-c:v','libx264','-pix_fmt','yuv420p','-preset','fast','-crf','18','-threads','2','-c:a','aac','-b:a','80k','-movflags','+faststart','../'+key+'.mp4'],{stdio:['pipe','inherit','inherit']})
 for(let i=0;i<20*fps;i++){
  if(!proc.stdin.write(frame(key,i/fps)))await once(proc.stdin,'drain')
 }
 proc.stdin.end()
 if((await once(proc,'exit'))[0])throw Error(key)
}
for(const key of process.argv.length>2?process.argv.slice(2):Object.keys(scenes))await encode(key)
