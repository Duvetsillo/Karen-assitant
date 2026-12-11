// Additive pixel layer: original six-room image remains unscaled and untouched.
export function drawLibrary(c){
  c.save();c.globalAlpha=1;c.lineWidth=1;c.textAlign='left';c.textBaseline='alphabetic';
  c.fillStyle='#171124';c.fillRect(768,0,336,512);
  c.fillStyle='#664e6c';c.fillRect(772,44,310,452);
  c.fillStyle='#2c2439';c.fillRect(780,52,294,436);
  c.fillStyle='#a46e4b';c.fillRect(788,60,278,420);
  for(let y=60;y<480;y+=14)for(let x=788;x<1066;x+=38){
    c.fillStyle=(x+y)%3?'#946344':'#a8714e';c.fillRect(x,y,37,13);
    c.fillStyle='#c28b5b';c.fillRect(x,y,37,1);
  }
  // Clear only the old outer wall at the extension of the existing hallway.
  c.fillStyle='#d2ac91';c.fillRect(720,264,84,52);
  for(let x=720;x<804;x+=21)for(let y=264;y<316;y+=26){c.strokeStyle='#987e79';c.strokeRect(x,y,21,26);}
  c.fillStyle='#513c5c';c.fillRect(728,252,60,12);c.fillRect(728,316,60,12);
  c.fillStyle='#cda365';c.fillRect(774,260,5,8);c.fillRect(774,312,5,8);
  function shelf(x,y,w,h){
    c.fillStyle='#3c2938';c.fillRect(x-3,y-3,w+6,h+6);
    c.fillStyle='#80533d';c.fillRect(x,y,w,h);
    for(let row=y+7;row<y+h-8;row+=24){
      c.fillStyle='#241e32';c.fillRect(x+5,row,w-10,19);
      for(let col=x+7;col<x+w-8;col+=7){c.fillStyle=['#b56e65','#738a95','#bba06a','#7b8f72'][Math.floor(col/7+row/24)%4];c.fillRect(col,row+3,5,15);}
      c.fillStyle='#bd8958';c.fillRect(x+3,row+20,w-6,3);
    }
  }
  shelf(800,76,108,78);shelf(936,76,108,78);shelf(1018,174,34,74);shelf(1018,334,34,132);
  c.fillStyle='#344b51';c.fillRect(814,350,180,108);
  c.strokeStyle='#b7a473';c.strokeRect(819,355,170,98);
  c.fillStyle='#492e38';c.fillRect(850,373,126,47);
  c.fillStyle='#bb8659';c.fillRect(846,368,130,43);
  c.fillStyle='#e8d5a3';c.fillRect(895,379,20,18);c.fillStyle='#6c5261';c.fillRect(904,379,2,18);
  c.fillStyle='#73505b';c.fillRect(880,425,34,25);c.fillStyle='#b98e64';c.fillRect(880,425,34,4);
  c.fillStyle='#43364f';c.fillRect(1024,267,26,35);c.fillStyle='#80d4cf';c.fillRect(1027,270,20,21);
  c.fillStyle='#1e4550';for(let y=275;y<288;y+=4)c.fillRect(1030,y,14,1);
  // A tiny bitmap alphabet avoids asynchronous font substitution in the static map.
  const letters={A:[14,17,17,31,17,17,17],B:[30,17,17,30,17,17,30],C:[14,17,16,16,16,17,14],
    E:[31,16,16,30,16,16,31],G:[14,17,16,23,17,17,14],I:[14,4,4,4,4,4,14],
    L:[16,16,16,16,16,16,31],O:[14,17,17,17,17,17,14],T:[31,4,4,4,4,4,4]};
  function label(text,x,y,size){for(const ch of text){const rows=letters[ch]??[];
    rows.forEach((bits,row)=>{for(let col=0;col<5;col++)if(bits&(1<<(4-col)))c.fillRect(x+col*size,y+row*size,size,size);});x+=6*size;}}
  c.fillStyle='#362639';c.fillRect(819,194,216,35);c.fillStyle='#ecd3a2';label('BIBLIOTECA',832,201,3);
  label('CATALOGO E',990,308,1);
  c.restore();
}
