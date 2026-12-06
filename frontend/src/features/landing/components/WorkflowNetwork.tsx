import { useEffect, useRef, useState } from 'react'

const cortex = 'M44 108C30 100 27 84 33 70C36 60 44 54 51 50C53 37 67 28 82 29C90 17 107 15 122 20C133 12 151 13 162 19C177 14 193 19 204 27C218 25 230 32 239 41C255 42 266 53 268 64C281 71 286 83 281 93C284 105 274 116 261 119C251 128 237 131 223 129C211 139 194 139 180 134C167 146 151 149 139 142C123 148 107 143 99 134C80 138 66 128 60 119C53 119 47 114 44 108Z'
const folds = [
  'M40 76C52 65 61 76 62 88S48 101 57 112',
  'M51 51C68 43 88 48 86 62S68 73 77 91S97 95 94 109S77 118 88 129',
  'M80 30C97 35 114 27 123 37S119 54 107 57S95 75 107 83',
  'M124 22C137 27 142 38 138 48S123 56 124 70S139 82 148 75',
  'M163 21C154 31 151 45 164 48S187 44 187 57S169 73 179 85',
  'M203 29C197 38 201 48 212 48S234 47 239 60S229 77 219 75',
  'M269 66C251 65 250 80 252 88S267 99 255 109',
  'M113 83C99 91 105 107 118 105S133 90 144 91S163 100 154 111',
  'M75 106C84 112 95 119 106 116S124 117 123 133',
  'M140 132C140 118 158 119 166 127S184 132 190 121',
  'M155 84C157 72 179 81 185 91S178 103 190 109S207 104 207 119',
  'M192 89C196 76 209 77 217 85S211 104 223 107S240 105 242 118',
]
const nerves = [
  'M43 83Q64 57 86 61Q102 45 126 48T162 31Q176 31 194 36L225 48Q244 51 265 67',
  'M48 99Q71 103 86 91Q108 78 126 80Q150 89 171 67Q191 56 209 67Q245 73 270 91',
  'M66 116Q82 114 104 123Q120 124 139 112Q159 103 176 123Q204 128 218 109Q242 99 260 109',
  'M86 61Q74 74 86 91Q102 100 104 123M126 48Q113 62 126 80Q141 95 139 112',
  'M162 31Q152 57 171 67Q174 92 158 100L151 130M194 36Q187 55 209 67Q225 88 218 109M225 48Q226 65 241 82L260 109',
]
const nodes = [[43,83],[48,99],[66,116],[86,61],[86,91],[104,123],[126,48],[126,80],[139,112],[151,130],[158,100],[162,31],[171,67],[176,123],[194,36],[209,67],[218,109],[225,48],[241,82],[260,109],[265,67],[270,91]]

export function WorkflowNetwork() {
  const graphic = useRef<SVGSVGElement>(null)
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    if (!graphic.current || typeof IntersectionObserver === 'undefined') return
    const observer = new IntersectionObserver(([entry]) => setVisible(entry.isIntersecting), { threshold: 0.15 })
    observer.observe(graphic.current)
    return () => observer.disconnect()
  }, [])

  return (
    <svg ref={graphic} data-visible={visible} className="workflow-network" viewBox="0 0 310 225" aria-hidden="true" focusable="false">
      <defs>
        <linearGradient id="brain-cortex" x1="0" y1="0" x2=".75" y2="1">
          <stop stopColor="#347aff" /><stop offset=".48" stopColor="#1748bb" /><stop offset="1" stopColor="#071b54" />
        </linearGradient>
        <linearGradient id="brain-rim"><stop stopColor="#55c4ff" /><stop offset=".7" stopColor="#6c9cff" /><stop offset="1" stopColor="#ff1744" /></linearGradient>
        <radialGradient id="brain-depth" cx=".37" cy=".29" r=".7">
          <stop stopColor="#75cbff" stopOpacity=".72" /><stop offset=".59" stopColor="#3c85ff" stopOpacity=".21" /><stop offset="1" stopColor="#071b54" stopOpacity="0" />
        </radialGradient>
        <linearGradient id="brain-beam" x2="0" y2="1"><stop stopColor="#2563eb" stopOpacity="0" /><stop offset="1" stopColor="#529bff" stopOpacity=".36" /></linearGradient>
        <linearGradient id="brain-base" x2="0" y2="1"><stop stopColor="#3666c5" /><stop offset="1" stopColor="#102458" /></linearGradient>
        <radialGradient id="brain-shadow"><stop stopColor="#133eab" stopOpacity=".36" /><stop offset="1" stopColor="#133eab" stopOpacity="0" /></radialGradient>
        <clipPath id="brain-outline"><path d={cortex} /></clipPath>
      </defs>
      <ellipse cx="156" cy="204" rx="116" ry="18" fill="url(#brain-shadow)" />
      <path d="M57 184v11c0 12 44 21 99 21s99-9 99-21v-11Z" fill="url(#brain-base)" />
      <ellipse cx="156" cy="184" rx="99" ry="23" className="fill-secondary" stroke="url(#brain-rim)" strokeWidth="1.5" />
      <ellipse cx="156" cy="181" rx="74" ry="16" fill="none" stroke="#4c91ff" strokeOpacity=".7" />
      <path d="M100 181l32-64h49l32 64c-26 11-87 11-113 0Z" fill="url(#brain-beam)" />
      <g className="workflow-network-nodes">
        <path d="M183 133C184 147 175 157 184 174L168 171C161 160 165 147 159 136Z" fill="url(#brain-cortex)" stroke="#629fff" strokeWidth="1.2" />
        <path d="M181 118C188 105 223 104 247 113C254 121 246 134 233 142C212 154 188 149 181 138Z" fill="url(#brain-cortex)" stroke="#719fff" strokeWidth="1.3" />
        <path d="M185 132q24 10 55-10m-53 15q22 10 44-5m-38 12q15 6 28-2" fill="none" stroke="#65a8ff" strokeOpacity=".65" strokeWidth="1.3" />
        <path d={cortex} fill="url(#brain-cortex)" stroke="url(#brain-rim)" strokeWidth="2" />
        <g clipPath="url(#brain-outline)">
          <rect x="28" y="12" width="259" height="139" fill="url(#brain-depth)" />
          <g fill="none" strokeLinecap="round">
            {folds.map((fold) => <path key={fold} d={fold} stroke="#071e5b" strokeOpacity=".62" strokeWidth="4.4" />)}
            {folds.map((fold) => <path key={fold} d={fold} transform="translate(0 -1.2)" stroke="#7bbcff" strokeOpacity=".58" strokeWidth="1.35" />)}
            {nerves.map((nerve, index) => <path key={nerve} d={nerve} stroke={index === 5 ? '#ff586c' : '#93d7ff'} strokeOpacity=".83" strokeWidth="1" />)}
          </g>
          {nodes.map(([x, y], index) => (
            <g key={x + ':' + y} fill={index > 16 ? '#ff4861' : '#a9e5ff'}>
              <circle cx={x} cy={y} r="4.8" opacity=".2" />
              <circle cx={x} cy={y} r="2.15" />
            </g>
          ))}
        </g>
      </g>
    </svg>
  )
}
