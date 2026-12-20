// Авторские миниатюры каталога. Геометрия вычисляется только по локальным темам.
const themes = {
  AZUR: ["063559","0AA9BD","FFE4A1","063456",0],
  PORT: ["352654","B05975","FFBC78","201D41",1],
  EMBER:["972E31","FF783C","FFE78B","361934",2],
  RIDGE:["0F3265","6599CF","F9F0DD","102744",3],
  TIDE: ["31275E","8654CD","FF9C7A","201444",4],
  WOOD: ["163B41","439478","F8E29E","06282C",5],
  NIGHT:["141C37","344E87","91EBE4","0F1633",6],
  RELAY:["74284A","D54264","FFC49B","310F3F",7],
  SAND: ["AD4736","EAA344","FFF3B7","552037",8],
  POLE: ["0C4665","3D8CA4","BEF5DB","0A2A43",9],
  PATH: ["387591","55A3AF","F8E29E","0C3042",5],
  LUMA: ["56428B","9283D3","FAF6B2","221F4D",6],
  ORBIT:["111435","3F296F","F9A2C1","1B102D",4],
  ION:  ["044B75","0C8FD6","E8FCFF","04224D",7],
  SKY:  ["0F395B","377EC1","FAE3CC","112542",3],
  ARCH: ["105260","0EA490","F9C483","10303A",0]
};
let artNumber = 0;
function art(code) {
  const [a,b,c,d,n] = themes[code] || themes.AZUR, k = ++artNumber;
  let s = (n+3)*179;
  const rnd = () => (s=s*16807%2147483647)/2147483647;
  const repeat = (num,fn) => Array.from({length:num},(_,i)=>fn(i)).join("");
  const path = (p,fill=d,op=1) => `<path fill="#${fill}" opacity="${op}" d="${p}"/>`;
  const circle = (x,y,r,fill=c,op=1) => `<circle cx="${x}" cy="${y}" r="${r}" fill="#${fill}" opacity="${op}"/>`;
  const sun = [220,105,201,124,188,185,220,160,220,106][n];
  const tree = (x,y,h) => path(`M${x} ${y}l${h*.22} ${h}h-${h*.44}Z`);
  const pine = (x,y,h) => tree(x,y,h*.55)+tree(x,y+h*.2,h*.65)+tree(x,y+h*.45,h*.65);
  const stars = repeat(34,()=>circle(320*rnd(),100*rnd(),.4+1.1*rnd(),"FFFFFF",.7*rnd()));
  const birds = repeat(4,i=>`<path d="M${i*18+118} ${39+22*rnd()}q6 0 7 5q3 -5 8 -6" stroke="#${d}" stroke-width="1.8" fill="none"/>`);
  let scene = "";
  if ([0,1,2,4,6].includes(n)) {
    scene += path("M0 117L46 94L105 113L190 125L272 89L320 95V180H0Z",a,.36);
    scene += path("M0 133H320V192H0Z", d,.65);
    scene += repeat(25,i=>path(`M${sun-25+rnd()*40} ${133+i*2}l${rnd()*34} 1h-${rnd()*60}Z`,c,.65));
  }
  if (n===0) {
    scene+=path("M0 53L58 75L90 126L120 135L0 149ZM320 97L276 84L256 120L221 135L320 150Z");
    scene+=path("M149 132L190 132L184 139L160 139Z")+path("M168 94L149 130H168ZM171 101L185 130H171Z",c)+birds;
  } else if ([1,2].includes(n)) {
    if(n===1) scene+=repeat(18,i=>path(`M${137+10*i} 132v-${rnd()*40}h13V132Z`,a));
    const tower = n===1?228:100;
    scene+=`<g transform="translate(${tower} 47)">`+path("M-6 15L-13 88H13L6 15ZM-11 8L0 0L11 8ZM-7 8H7V17H-7Z")+
        path("M-4 10H4V16H-4Z","FFF6C8")+path(n===2?"M6 10L220 -33V23L6 16Z":"M-6 10L-218 -25V25L-6 16Z",c,.45)+
        path("M-73 93L-24 75L9 73L68 89L96 105H-132Z")+"</g>"+birds;
  } else if ([3,5,9].includes(n)) {
    scene+=path("M0 135L35 71L52 91L107 48L195 132L251 75L320 119V200H0Z",a,.52);
    scene+=path("M0 124L62 96L101 119L199 26L243 66L262 61L320 120V201H0Z",a);
    scene+=path("M123 99L199 26L243 66L218 60L204 69L188 48L191 61L171 57Z",c,.84);
    scene+=path("M0 114Q160 190 320 104V192H0Z");
    scene+=repeat(30,i=>pine(i*12, 94+rnd()*48,38+rnd()*36));
    scene+=path("M154 141Q114 151 150 158Q200 163 129 190H222Q218 162 169 158Q133 153 154 141",c,.7);
    if(n===5) scene+=pine(57,31,147)+pine(20,10,158)+pine(290,28,149);
    if(n===9) scene+=path("M0 12L155 70L209 5L123 39Z",c,.65);
  } else if (n===4 || n===6) {
    scene+=`<ellipse cx="${sun}" cy="74" rx="89" ry="11" stroke="#${c}" fill="none" stroke-width="4" transform="rotate(-22 ${sun} 74)"/>`;
    scene+=path("M0 143L57 88L102 93L106 105L143 136L0 179ZM320 89L284 117L223 154L320 170Z");
    scene+=path("M48 97V59H76V98H71V65H54V99Z")+circle(61,81,4,"FFFFFF");
  } else if (n===7) {
    scene+=repeat(20,i=>path(`M${i*18} 113v-${rnd()*61}h16v65Z`,a,.9));
    scene+=path("M0 110H320V194H0Z")+path("M0 161L149 110L85 156ZM320 161L163 110L245 156Z",c,.9);
    scene+=path("M145 123L151 116H174L185 123V137H140V123Z",b)+path("M145 125H181V129H145Z",c);
  } else {
    scene+=path("M0 127L94 63L261 150L320 84V192H0Z",a)+path("M0 144L118 88L248 152L320 118V192H0Z",d,.76);
    scene+=path("M164 139L187 43L199 137ZM211 139L226 80L240 141Z")+birds;
  }
  return `<svg class="cover" viewBox="0 0 320 182" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <defs><linearGradient id="v${k}" x1="0" y1="0" x2="0" y2="1">
    <stop stop-color="#${a}"/><stop offset=".53" stop-color="#${b}"/><stop offset="1" stop-color="#${c}"/>
    </linearGradient></defs><rect width="320" height="182" fill="url(#v${k})"/>
    ${stars}${circle(sun,74,56,c,.17)}${circle(sun,74,42,c,.22)}${circle(sun,74,[4,7].includes(n)?44:29)}
    ${scene}${path("M0 152Q61 188 114 170Q236 193 320 146V200H0Z",d,.8)}</svg>`;
}
