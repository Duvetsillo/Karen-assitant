import { useId } from 'react';
import { Check } from 'lucide-react';
import { PET_STYLES, type PetStyle } from '../../shared/types';
import { petStyles } from '../../shared/pet-styles';

function Portrait({ style, arms, legs }: { style: PetStyle; arms: boolean; legs: boolean }) {
  const id = useId();
  const cloud = style === 'cloud', orbit = style === 'orbit' || style === 'midnight', sprite = style === 'sprite', bloom = style === 'bloom', cape = style === 'cape', nebula = style === 'nebula', clean = style === 'renewed' || cape || nebula;
  const fox = style === 'fox', axolotl = style === 'axolotl', dragon = style === 'dragon', shaped = clean || fox || axolotl || dragon;
  return <svg viewBox="0 0 150 120" aria-hidden="true" focusable="false">
    <defs><linearGradient id={id} x2=".8" y2="1"><stop stopColor={fox ? '#ffe3c8' : axolotl ? '#fff0f8' : dragon ? '#dcfff4' : nebula ? '#8c86dc' : cape ? '#e6e2ff' : style === 'midnight' ? '#a3add6' : style === 'ember' ? '#fff1d2' : cloud || bloom ? '#fff0fc' : sprite ? '#fff9e8' : '#e0f8ff'}/><stop offset="1" stopColor={fox ? '#e8826c' : axolotl ? '#ea93c4' : dragon ? '#4fb3ad' : nebula ? '#2f2678' : cape ? '#8078d2' : style === 'aurora' ? '#68b9b9' : style === 'ember' ? '#d59b7b' : style === 'midnight' ? '#3c4c78' : cloud ? '#b5a4cf' : orbit ? '#566e93' : bloom ? '#d5a9d6' : sprite ? '#80c9e4' : '#7dc4e7'}/></linearGradient></defs>
    <ellipse cx="75" cy="109" rx="35" ry="4" fill="#8be4f3" opacity=".12"/>
    <g visibility={legs ? 'visible' : 'hidden'} fill={`url(#${id})`} stroke="#e8faff" strokeWidth="1.5"><path d="M59 92l-4 13q-13 2-12 8h25l4-21m19 0 4 13q13 2 12 8H82l-4-21"/></g>
    {fox && <path d="M96 96c22 2 34-12 32-40 16 16 18 34 9 45-10 11-28 11-41 5Z" fill={`url(#${id})`} stroke="#fff0e2"/>}
    {fox && <path d="M128 56c10 10 15 20 14 29l-5-6-4 8-5-9Z" fill="#a5eefa"/>}
    {dragon && <g stroke="#fff0dc"><path d="M34 70 6 50l4 16-6 4 9 8-2 9 23 1ZM116 70l28-20-4 16 6 4-9 8 2 9-23 1Z" fill="#ffc094"/><path d="M96 100c18 8 34 2 34-12l5 1c0 18-20 26-39 18Z" fill={`url(#${id})`}/><path d="m133 72 6 9-7 10-6-10Z" fill="#f3b4ee"/><path d="M52 40C52 26 54 18 47 8c12 4 18 16 17 28ZM98 40c0-14-2-22 5-32-12 4-18 16-17 28Z" fill="#ffeccb"/></g>}
    {axolotl && <g fill="none" stroke="#f07fc0" strokeWidth="6" strokeLinecap="round"><path d="M42 44 28 20M34 56 12 40M32 70 8 66M108 44l14-24M116 56l22-16M118 70l24-4"/><path d="M42 44 28 20M34 56 12 40M32 70 8 66M108 44l14-24M116 56l22-16M118 70l24-4" stroke="#ffd5ec" strokeWidth="1.5"/></g>}
    {axolotl ? null : orbit ? <g fill="#c7ecf9" stroke="#93e4f4" strokeWidth="3"><path d="M52 40L48 19M98 40l4-21"/><circle cx="48" cy="17" r="6"/><circle cx="102" cy="17" r="6"/></g> : <g fill={`url(#${id})`} stroke="#e3e5ff" strokeWidth="1"><path d={dragon ? 'M36 52C22 50 12 42 6 30c14 0 28 6 36 14Z' : fox ? 'M57 45C32 38 24 22 28 3c16 6 32 20 37 34' : clean ? 'M55 45C36 36 30 24 32 7c14 5 27 18 31 31' : cloud ? 'M53 45C22 40 28 7 42 17c12 8 16 16 11 28' : 'M53 44C30 32 51 24 33 7c28 6 34 26 20 37'}/><path d={dragon ? 'M114 52c14-2 24-10 30-22-14 0-28 6-36 14Z' : fox ? 'M93 45c25-7 33-23 29-42-16 6-32 20-37 34' : clean ? 'M95 45c19-9 25-21 23-38-14 5-27 18-31 31' : cloud ? 'M97 45c31-5 25-38 11-28-12 8-16 16-11 28' : 'M97 44c23-12 2-20 20-37-28 6-34 26-20 37'}/></g>}
    {nebula && <path d="M23 98C27 86 123 76 127 86" fill="none" stroke="#b9a6ee" strokeWidth="2"/>}
    {cape && <path d="M61 88c-3 11-12 18-22 24 6 5 12 4 17 0 6 5 13 5 19 1 6 4 13 4 19-1 5 4 11 5 17 0-10-6-19-13-22-24Z" fill={`url(#${id})`} stroke="#8ff3ff" strokeWidth="1.2"/>}
    <g fill={`url(#${id})`} stroke="#e3f6ff" strokeWidth="1.2">
      <path visibility={arms ? 'visible' : 'hidden'} d="M37 68c-28-8-25 20-7 18l13-8m70-10c28-8 25 20 7 18l-13-8"/>
      <path d={cape ? 'M75 32c27-1 45 14 45 36 0 18-18 29-45 29S30 86 30 68c0-22 18-37 45-36Z' : shaped ? 'M75 32c27-1 46 13 47 37 1 16-6 24-9 31-3 8-4 13-11 13-6 0-9-6-15-4-5 1-7 5-12 5s-7-4-12-5c-6-2-9 4-15 4-7 0-8-5-11-13-3-7-10-15-9-31 1-24 20-38 47-37Z' : style === 'aurora' ? 'M75 28c18 13 46 27 44 52-1 22-18 31-44 31S32 102 31 80c-2-25 26-39 44-52Z' : style === 'ember' ? 'M75 32c29 1 45 21 43 45-1 17-18 24-43 35-25-11-42-18-43-35-2-24 14-44 43-45Z' : bloom ? 'M75 29c8-16 22-12 25 5 20-10 32 2 24 20 19 8 18 25 1 33 7 20-8 28-24 20-12 16-26 13-35 0-21 8-32-1-26-20-21-11-19-25-2-34-6-17 8-28 24-19 4-5 8-7 13-5Z' : sprite ? 'M75 28c32 0 45 20 45 46s-14 35-45 35-45-10-45-35 13-46 45-46Z' : cloud ? 'M75 36c15-13 35-2 34 12 22 3 23 26 11 34 7 22-13 30-28 23-9 12-27 11-35 0-24 8-35-8-29-24-16-13-6-32 10-33 3-16 22-22 37-12Z' : orbit ? 'M75 34c34 0 47 18 44 42-1 21-13 29-44 29s-43-8-44-29c-3-24 10-42 44-42Z' : 'M75 33c38-3 54 23 43 49-8 15-6 27-21 23-14-9-14 12-28 1-13-11-20 10-29-6-2-12-15-16-11-35 4-23 22-32 46-32Z'}/>
    </g>
    <g visibility={arms ? 'visible' : 'hidden'} fill="#d8f7ff" stroke="#f7ffff" strokeWidth="1"><circle cx="27" cy="83" r="8"/><circle cx="123" cy="83" r="8"/></g>
    <rect x="40" y="55" width="70" height="35" rx="16" fill="#1b304b" stroke="#c4efff" strokeOpacity=".7"/>
    <g fill="#bcf6ff"><ellipse cx="59" cy="71" rx="8" ry="11"/><ellipse cx="91" cy="71" rx="8" ry="11"/></g>
    <g fill="#2b4d79"><ellipse cx="60" cy="72" rx="4" ry="6"/><ellipse cx="90" cy="72" rx="4" ry="6"/></g>
    <g fill="white"><ellipse cx="57" cy="67" rx="2" ry="3"/><ellipse cx="87" cy="67" rx="2" ry="3"/></g>
    <path d="M70 82q5 4 10 0" fill="none" stroke="#dcfaff" strokeWidth="2" strokeLinecap="round"/>
    {fox && <path d="M31 88c14-3 28 4 44 2 16 2 30-5 44-2-2 6-4 8-6 12-3 8-4 13-11 13-6 0-9-6-15-4-5 1-7 5-12 5s-7-4-12-5c-6-2-9 4-15 4-7 0-8-5-11-13-2-4-5-8-6-12Z" fill="#fff5ea"/>}
    {axolotl && <g fill="#e56fb2" opacity=".6"><circle cx="75" cy="42" r="3"/><circle cx="65" cy="45" r="2"/><circle cx="85" cy="45" r="2"/></g>}
    {shaped && !nebula && <path d="M75 104c-7-5-9-8-6-11 2-2 5-1 6 1 1-2 4-3 6-1 3 3 1 6-6 11Z" fill="#d8f8ff" stroke={cape ? '#3c3f86' : 'none'} strokeWidth="1.5"/>}
    {cape && <g fill="#dcd8ff" stroke="#f1f8ff"><circle cx="24" cy="94" r="5.5"/><circle cx="126" cy="92" r="5.5"/></g>}
    {nebula && <g><path d="M23 98c4 12 100 0 104-12" fill="none" stroke="#e6dcff" strokeWidth="2.5" strokeLinecap="round"/><circle cx="107" cy="98" r="5" fill="#f3c4ea"/><g fill="#fff"><circle cx="70" cy="41" r="1.2"/><circle cx="92" cy="45" r="1.6"/><circle cx="54" cy="47" r="1.2"/><circle cx="38" cy="96" r="1.2"/></g></g>}
    {orbit && <path d="M66 98h18" stroke="#b5efff" strokeWidth="3" strokeDasharray="4 3"/>}
  </svg>;
}
export function StylePicker({ value, onChange, arms = true, legs = true }: { value: PetStyle; onChange: (style: PetStyle) => void; arms?: boolean; legs?: boolean }) {
  return <fieldset className="pet-styles"><legend className="sr-only">Estilo de Karen</legend>
    {PET_STYLES.map(style => <label className={`pet-style-card ${value === style ? 'selected' : ''}`} key={style}>
      <input type="radio" name="pet-style" value={style} checked={value === style} onChange={() => onChange(style)}/>
      <Portrait style={style} arms={arms} legs={legs}/><span className="pet-style-name">{petStyles[style].name}{value === style && <Check size={14} aria-hidden="true"/>}</span><small>{petStyles[style].description}</small>
    </label>)}
  </fieldset>;
}
