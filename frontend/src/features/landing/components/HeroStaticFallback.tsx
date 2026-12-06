export function HeroStaticFallback() {
  return (
    <svg aria-hidden="true" viewBox="0 0 360 410" fill="none" className="size-full">
      <defs>
        <linearGradient id="hero-shell" x1="80" y1="85" x2="286" y2="294" gradientUnits="userSpaceOnUse">
          <stop stopColor="#ffffff" /><stop offset=".48" stopColor="#e7eefb" /><stop offset="1" stopColor="#9baecc" />
        </linearGradient>
        <linearGradient id="hero-glass" x1="118" y1="112" x2="246" y2="214" gradientUnits="userSpaceOnUse">
          <stop stopColor="#304969" /><stop offset=".52" stopColor="#111c32" /><stop offset="1" stopColor="#0a1429" />
        </linearGradient>
        <linearGradient id="hero-blue" x1="55" y1="44" x2="287" y2="169" gradientUnits="userSpaceOnUse">
          <stop stopColor="#6ba8ff" /><stop offset=".52" stopColor="#2563eb" /><stop offset="1" stopColor="#16337d" />
        </linearGradient>
        <linearGradient id="hero-base" x1="100" y1="320" x2="257" y2="366" gradientUnits="userSpaceOnUse">
          <stop stopColor="#f1f6ff" /><stop offset="1" stopColor="#8096bf" />
        </linearGradient>
        <radialGradient id="hero-shadow">
          <stop stopColor="#3153a0" stopOpacity=".32" /><stop offset="1" stopColor="#3153a0" stopOpacity="0" />
        </radialGradient>
      </defs>
      <ellipse cx="180" cy="370" rx="133" ry="24" fill="url(#hero-shadow)" />
      <path d="M60 342v13c0 14 54 25 120 25s120-11 120-25v-13Z" fill="url(#hero-base)" />
      <path d="M82 350c17 11 54 18 98 18s81-7 98-18" stroke="#3976ed" strokeWidth="2" />
      <ellipse cx="180" cy="342" rx="120" ry="24" fill="#3265c7" stroke="#81a9fb" />
      <path d="M195 365c36-1 64-6 83-13" stroke="#ff4869" strokeWidth="2" />
      <ellipse cx="180" cy="331" rx="93" ry="19" fill="#ebf2fd" stroke="#a9b9d3" />
      <ellipse cx="180" cy="335" rx="73" ry="15" stroke="#3573dd" strokeOpacity=".28" />
      <rect x="166" y="213" width="28" height="17" rx="11" fill="#415679" />
      <path d="M109 245c-12 2-19 14-23 28l-8 21c-3 12 5 21 15 21 12 0 20-8 25-20l13-31Z" fill="url(#hero-shell)" stroke="#a9bbd7" />
      <path d="M251 245c12 2 19 14 23 28l8 21c3 12-5 21-15 21-12 0-20-8-25-20l-13-31Z" fill="url(#hero-shell)" stroke="#a9bbd7" />
      <path d="M112 257c5-19 23-27 43-27h50c20 0 38 8 43 27l2 28c0 21-18 36-40 36h-60c-22 0-40-15-40-36Z" fill="url(#hero-shell)" stroke="#a9bbd7" />
      <rect x="152" y="254" width="56" height="26" rx="9" fill="#c5d6f4" stroke="#b0c4e6" />
      <path d="M163 267h12l4-5 5 9 4-4h9" stroke="#2563eb" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
      <path d="M76 150v-15a104 94 0 0 1 208 0v15" stroke="#1e3b76" strokeWidth="11" strokeLinecap="round" />
      <path d="M78 149v-14a102 92 0 0 1 204 0v14" stroke="url(#hero-blue)" strokeWidth="7" strokeLinecap="round" />
      <rect x="74" y="90" width="212" height="134" rx="44" fill="url(#hero-shell)" stroke="#b6c8df" />
      <rect x="91" y="105" width="178" height="104" rx="33" fill="url(#hero-glass)" stroke="#526b8b" strokeWidth="2" />
      <path d="M105 139c7-17 20-24 38-24h73c17 0 31 7 39 17" stroke="#9ec5ff" strokeOpacity=".23" strokeWidth="3" strokeLinecap="round" />
      <rect x="126" y="146" width="26" height="16" rx="8" fill="#caeaff" />
      <rect x="206" y="146" width="26" height="16" rx="8" fill="#caeaff" />
      <path d="M169 177c5 6 17 6 22 0" stroke="#93c5fd" strokeWidth="2.5" strokeLinecap="round" />
      <rect x="57" y="130" width="26" height="58" rx="12" fill="url(#hero-blue)" stroke="#173f87" />
      <rect x="277" y="130" width="26" height="58" rx="12" fill="url(#hero-blue)" stroke="#173f87" />
      <path d="M290 184v9c0 10-13 18-30 18h-12" stroke="#22375c" strokeWidth="5" strokeLinecap="round" />
      <rect x="237" y="207" width="18" height="8" rx="4" fill="#4b8cff" />
      <circle cx="244" cy="187" r="2" fill="#ff4869" />
    </svg>
  )
}
