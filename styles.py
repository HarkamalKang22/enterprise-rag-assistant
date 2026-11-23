def load_css():
    return """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

    /* ================= GLOBAL THEME ================= */
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }

    .stApp {
        background:
            radial-gradient(ellipse at top left, rgba(79,70,229,.16), transparent 40%),
            radial-gradient(ellipse at bottom right, rgba(124,58,237,.13), transparent 40%),
            #080D1B;
        color: #E5E7EB;
    }

    [data-testid="stHeader"] {
        background: transparent;
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #111827, #0B1120);
        border-right: 1px solid rgba(139,92,246,.2);
    }

    [data-testid="stSidebar"] * {
        color: #E5E7EB;
    }

    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
        max-width: 1450px;
    }

    /* ================= SIDEBAR TOGGLE ARROW ================= */
    [data-testid="stExpandSidebarButton"],
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="stSidebarCollapseButton"],
    [data-testid="stExpandSidebarButton"] *,
    [data-testid="stSidebarCollapsedControl"] *,
    [data-testid="stSidebarCollapseButton"] * {
        color: #C7D2FE !important;
        fill: #C7D2FE !important;
    }

    [data-testid="stExpandSidebarButton"]:hover,
    [data-testid="stSidebarCollapsedControl"]:hover {
        background: rgba(99,102,241,.25) !important;
        border-radius: 8px;
    }

    /* ================= HEADINGS AND TEXT ================= */
    h1, h2, h3, h4, h5 {
        color: #F8FAFC !important;
        font-weight: 750 !important;
    }

    p, li, label {
        color: #D1D5DB;
    }

    [data-testid="stCaptionContainer"],
    [data-testid="stCaptionContainer"] * {
        color: #A5B4CC !important;
    }

    [data-testid="stText"],
    [data-testid="stText"] * {
        color: #E5E7EB !important;
    }

    [data-testid="stMarkdownContainer"] code {
        background: rgba(99,102,241,.2);
        color: #E0E7FF;
        border-radius: 6px;
        padding: 2px 6px;
    }

    hr {
        border-color: rgba(129,140,248,.2) !important;
    }

    /* ================= ALERT BOXES ================= */
    [data-testid="stAlert"] {
        background: rgba(79,70,229,.15) !important;
        border: 1px solid rgba(129,140,248,.35) !important;
        border-radius: 12px !important;
    }

    [data-testid="stAlert"] * {
        color: #E0E7FF !important;
    }

    [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) {
        background: rgba(34,197,94,.13) !important;
        border-color: rgba(34,197,94,.45) !important;
    }

    [data-testid="stAlert"]:has([data-testid="stAlertContentSuccess"]) * {
        color: #BBF7D0 !important;
    }

    [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) {
        background: rgba(245,158,11,.13) !important;
        border-color: rgba(245,158,11,.45) !important;
    }

    [data-testid="stAlert"]:has([data-testid="stAlertContentWarning"]) * {
        color: #FDE68A !important;
    }

    [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) {
        background: rgba(239,68,68,.13) !important;
        border-color: rgba(239,68,68,.45) !important;
    }

    [data-testid="stAlert"]:has([data-testid="stAlertContentError"]) * {
        color: #FECACA !important;
    }

    /* ================= METRIC CARDS ================= */
    [data-testid="stMetric"] {
        background: linear-gradient(145deg, #17213A, #111827);
        padding: 18px;
        border: 1px solid rgba(129,140,248,.22);
        border-radius: 16px;
        box-shadow: 0 5px 18px rgba(0,0,0,.15);
        transition: all .3s ease;
    }

    [data-testid="stMetric"]:hover {
        transform: translateY(-5px);
        border-color: #818CF8;
        box-shadow: 0 10px 28px rgba(99,102,241,.2);
    }

    [data-testid="stMetricLabel"],
    [data-testid="stMetricLabel"] * {
        color: #A5B4FC !important;
    }

    [data-testid="stMetricValue"],
    [data-testid="stMetricValue"] * {
        color: #FFFFFF !important;
        font-weight: 800;
    }

    /* ================= BUTTONS ================= */
    .stButton button {
        background: linear-gradient(110deg, #4F46E5, #7C3AED);
        color: #FFFFFF !important;
        border: 1px solid rgba(196,181,253,.4);
        border-radius: 11px;
        font-weight: 700;
        transition: all .3s ease;
        box-shadow: 0 4px 15px rgba(79,70,229,.18);
    }

    .stButton button * {
        color: #FFFFFF !important;
    }

    .stButton button:hover {
        transform: translateY(-3px);
        background: linear-gradient(110deg, #6366F1, #9333EA);
        box-shadow: 0 8px 24px rgba(124,58,237,.35);
        border-color: #C4B5FD;
    }

    .stButton button:active {
        transform: scale(.97);
    }

    /* ================= SECTION NAVIGATION (segmented control) ================= */
    [data-testid="stBaseButton-segmented_control"] {
        background: rgba(30,41,59,.75) !important;
        border: 1px solid rgba(129,140,248,.3) !important;
        border-radius: 10px !important;
        transition: all .25s ease;
    }

    [data-testid="stBaseButton-segmented_control"],
    [data-testid="stBaseButton-segmented_control"] * {
        color: #C7D2FE !important;
    }

    [data-testid="stBaseButton-segmented_control"]:hover {
        border-color: #818CF8 !important;
        background: rgba(99,102,241,.25) !important;
    }

    [data-testid="stBaseButton-segmented_controlActive"] {
        background: linear-gradient(110deg, #4F46E5, #7C3AED) !important;
        border: 1px solid #C4B5FD !important;
        border-radius: 10px !important;
        box-shadow: 0 4px 16px rgba(99,102,241,.35);
    }

    [data-testid="stBaseButton-segmented_controlActive"],
    [data-testid="stBaseButton-segmented_controlActive"] * {
        color: #FFFFFF !important;
        font-weight: 700;
    }
    /* ================= SECTION BUTTONS (extra selectors) ================= */
    [data-testid="stButtonGroup"] button,
    [data-testid="stButtonGroup"] button * {
        background: rgba(30,41,59,.85) !important;
        color: #C7D2FE !important;
        border: 1px solid rgba(129,140,248,.3) !important;
    }

    [data-testid="stButtonGroup"] button[aria-checked="true"],
    [data-testid="stButtonGroup"] button[aria-pressed="true"],
    [data-testid="stButtonGroup"] button[kind="segmented_controlActive"] {
        background: linear-gradient(110deg, #4F46E5, #7C3AED) !important;
        border-color: #C4B5FD !important;
    }

    [data-testid="stButtonGroup"] button[aria-checked="true"] *,
    [data-testid="stButtonGroup"] button[aria-pressed="true"] *,
    [data-testid="stButtonGroup"] button[kind="segmented_controlActive"] * {
        color: #FFFFFF !important;
    }

    /* ================= BOTTOM BAR BEHIND CHAT INPUT ================= */
    [data-testid="stBottom"],
    [data-testid="stBottom"] > div,
    [data-testid="stBottomBlockContainer"] {
        background: #080D1B !important;
    }
    /* ================= RADIO ================= */
    [data-testid="stRadio"] label,
    [data-testid="stRadio"] label * {
        color: #E5E7EB !important;
    }

    /* ================= INPUT FIELDS (dark text on white) ================= */
    .stTextInput input,
    .stTextArea textarea,
    .stNumberInput input,
    .stDateInput input,
    .stTimeInput input {
        background: #FFFFFF !important;
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        border: 1px solid #9CA3AF !important;
        border-radius: 10px !important;
        caret-color: #4F46E5 !important;
    }

    .stTextInput input::placeholder,
    .stTextArea textarea::placeholder,
    .stNumberInput input::placeholder {
        color: #6B7280 !important;
        -webkit-text-fill-color: #6B7280 !important;
        opacity: 1 !important;
    }

    .stTextInput label,
    .stTextArea label,
    .stSelectbox label,
    .stMultiSelect label,
    .stNumberInput label,
    .stDateInput label,
    .stRadio label {
        color: #E5E7EB !important;
    }

    .stTextInput input:focus,
    .stTextArea textarea:focus,
    .stNumberInput input:focus {
        border: 2px solid #6366F1 !important;
        box-shadow: 0 0 0 3px rgba(99,102,241,.15) !important;
        outline: none !important;
    }

    [data-testid="stNumberInputStepUp"],
    [data-testid="stNumberInputStepDown"] {
        background: #E5E7EB !important;
        color: #111827 !important;
    }

    [data-testid="stNumberInputStepUp"] *,
    [data-testid="stNumberInputStepDown"] * {
        color: #111827 !important;
        fill: #111827 !important;
    }

    /* ================= CHAT INPUT ================= */
    [data-testid="stChatInput"] {
        background: #FFFFFF !important;
        border: 2px solid #818CF8 !important;
        border-radius: 15px !important;
        box-shadow: 0 5px 20px rgba(99,102,241,.15);
        transition: all .3s ease;
    }

    [data-testid="stChatInput"]:focus-within {
        border-color: #4F46E5 !important;
        box-shadow: 0 0 0 3px rgba(99,102,241,.2);
    }

    [data-testid="stChatInput"] textarea,
    [data-testid="stChatInput"] textarea:focus {
        background: #FFFFFF !important;
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
        caret-color: #4F46E5 !important;
    }

    [data-testid="stChatInput"] textarea::placeholder {
        color: #6B7280 !important;
        -webkit-text-fill-color: #6B7280 !important;
        opacity: 1 !important;
    }

    [data-testid="stChatInput"] button {
        color: #4F46E5 !important;
    }

    /* ================= SELECT BOX / MULTISELECT ================= */
    [data-baseweb="select"] > div {
        background: #FFFFFF !important;
        color: #111827 !important;
        border-color: #9CA3AF !important;
        border-radius: 10px !important;
    }

    [data-baseweb="select"] input {
        color: #111827 !important;
        -webkit-text-fill-color: #111827 !important;
    }

    [data-baseweb="select"] span,
    [data-baseweb="select"] svg {
        color: #111827 !important;
        fill: #111827 !important;
    }

    [data-baseweb="popover"],
    [data-baseweb="menu"],
    [role="listbox"],
    [role="option"] {
        background: #FFFFFF !important;
        color: #111827 !important;
    }

    [role="option"] * {
        color: #111827 !important;
    }

    [role="option"]:hover,
    [role="option"][aria-selected="true"] {
        background: #E0E7FF !important;
    }

    /* Selected document tags inside multiselect */
    [data-baseweb="tag"] {
        background: #4F46E5 !important;
        border-radius: 8px !important;
    }

    [data-baseweb="tag"] span,
    [data-baseweb="tag"] svg {
        color: #FFFFFF !important;
        fill: #FFFFFF !important;
    }

    /* Tooltips (help="...") */
    [data-testid="stTooltipContent"],
    [data-testid="stTooltipContent"] * {
        background: #1E293B !important;
        color: #F8FAFC !important;
    }

    /* ================= PDF UPLOAD AREA ================= */
    [data-testid="stFileUploader"] {
        background: linear-gradient(135deg, rgba(79,70,229,.20), rgba(139,92,246,.16)) !important;
        border: 1px solid #6366F1 !important;
        border-radius: 16px !important;
        padding: 14px !important;
        box-shadow: 0 0 15px rgba(99,102,241,.12);
        transition: all .35s ease;
    }

    [data-testid="stFileUploader"]:hover {
        border-color: #A5B4FC !important;
        box-shadow: 0 0 25px rgba(99,102,241,.3);
        transform: translateY(-3px);
    }

    [data-testid="stFileUploaderDropzone"] {
        background: rgba(15,23,42,.6) !important;
        border: 1px dashed rgba(165,180,252,.5) !important;
        border-radius: 12px !important;
    }

    [data-testid="stFileUploader"] label,
    [data-testid="stFileUploader"] small,
    [data-testid="stFileUploader"] span,
    [data-testid="stFileUploader"] section,
    [data-testid="stFileUploader"] p {
        color: #E0E7FF !important;
    }

    [data-testid="stFileUploader"] button {
        background: linear-gradient(110deg, #4F46E5, #9333EA) !important;
        color: #FFFFFF !important;
        border: 1px solid #A5B4FC !important;
        border-radius: 10px !important;
        font-weight: 700 !important;
        transition: all .3s ease !important;
    }

    [data-testid="stFileUploader"] button * {
        color: #FFFFFF !important;
    }

    [data-testid="stFileUploader"] button:hover {
        transform: scale(1.05);
        box-shadow: 0 0 18px rgba(139,92,246,.5);
    }

    /* ================= DOWNLOAD / EXPORT BUTTON ================= */
    [data-testid="stDownloadButton"] button {
        background: linear-gradient(110deg, #4F46E5, #7C3AED, #2563EB) !important;
        background-size: 200% 100% !important;
        color: #FFFFFF !important;
        border: 1px solid #A5B4FC !important;
        border-radius: 12px !important;
        font-weight: 800 !important;
        letter-spacing: .3px;
        box-shadow: 0 5px 18px rgba(99,102,241,.2);
        animation: exportGlow 3s ease-in-out infinite;
        transition: all .3s ease !important;
    }

    [data-testid="stDownloadButton"] button * {
        color: #FFFFFF !important;
    }

    [data-testid="stDownloadButton"] button:hover {
        background-position: 100% 0 !important;
        transform: translateY(-4px) scale(1.02);
        box-shadow: 0 8px 25px rgba(99,102,241,.4), 0 0 15px rgba(139,92,246,.3);
        border-color: #C4B5FD !important;
    }

    [data-testid="stDownloadButton"] button:active {
        transform: scale(.97);
    }

    @keyframes exportGlow {
        0%, 100% { box-shadow: 0 5px 15px rgba(99,102,241,.15); }
        50% { box-shadow: 0 5px 23px rgba(139,92,246,.35); }
    }

    /* ================= CHAT MESSAGES ================= */
    [data-testid="stChatMessage"] {
        background: rgba(30,41,59,.65);
        border: 1px solid rgba(129,140,248,.15);
        border-radius: 16px;
        padding: 15px;
        margin-bottom: 12px;
        transition: border-color .3s ease;
    }

    [data-testid="stChatMessage"]:hover {
        border-color: rgba(129,140,248,.5);
    }

    [data-testid="stChatMessage"] p,
    [data-testid="stChatMessage"] li {
        color: #E5E7EB;
    }

    /* ================= CONTAINERS WITH BORDER ================= */
    [data-testid="stVerticalBlockBorderWrapper"] {
        border-color: rgba(129,140,248,.25) !important;
        border-radius: 14px !important;
    }

    /* ================= TABS (kept for compatibility) ================= */
    .stTabs [data-baseweb="tab-list"] {
        gap: 10px;
        border-bottom: 1px solid rgba(129,140,248,.2);
    }

    .stTabs [data-baseweb="tab"] {
        color: #A5B4FC;
        background: transparent;
        border-radius: 9px 9px 0 0;
        transition: all .3s ease;
    }

    .stTabs [aria-selected="true"] {
        color: #FFFFFF !important;
        background: rgba(99,102,241,.2) !important;
        border-bottom: 2px solid #818CF8;
    }

    /* ================= EXPANDERS ================= */
    [data-testid="stExpander"] {
        background: rgba(30,41,59,.55);
        border: 1px solid rgba(129,140,248,.2);
        border-radius: 13px;
        transition: all .3s ease;
    }

    [data-testid="stExpander"]:hover {
        border-color: #818CF8;
    }

    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary * {
        color: #E0E7FF !important;
    }
    /* ================= EXPANDER HEADER FIX (dark background) ================= */
    [data-testid="stExpander"] details,
    [data-testid="stExpander"] summary,
    [data-testid="stExpanderDetails"] {
        background: transparent !important;
        border-color: rgba(129,140,248,.2) !important;
    }

    [data-testid="stExpander"] summary:hover {
        background: rgba(99,102,241,.15) !important;
    }

    [data-testid="stExpander"] summary,
    [data-testid="stExpander"] summary *,
    [data-testid="stExpander"] summary svg {
        color: #E0E7FF !important;
        fill: #E0E7FF !important;
    }
    /* ================= DATAFRAME ================= */
    [data-testid="stDataFrame"] {
        border: 1px solid rgba(129,140,248,.25);
        border-radius: 12px;
        overflow: hidden;
    }

    /* ================= CUSTOM COMPONENT CLASSES ================= */
    .feature-card {
        background: linear-gradient(145deg, #17213A, #111827);
        border: 1px solid rgba(129,140,248,.25);
        border-radius: 16px;
        padding: 20px;
        height: 100%;
        transition: all .3s ease;
    }

    .feature-card:hover {
        transform: translateY(-5px);
        border-color: #818CF8;
        box-shadow: 0 10px 28px rgba(99,102,241,.2);
    }

    .feature-icon { font-size: 26px; margin-bottom: 10px; }
    .feature-title { color: #FFFFFF; font-weight: 700; font-size: 16px; margin-bottom: 6px; }
    .feature-description { color: #A5B4CC; font-size: 13px; line-height: 1.6; }

    .brand { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; }

    .brand-icon {
        width: 42px;
        height: 42px;
        display: flex;
        align-items: center;
        justify-content: center;
        border-radius: 12px;
        background: linear-gradient(135deg, #4F46E5, #9333EA);
        color: #FFFFFF;
        font-size: 20px;
        box-shadow: 0 0 18px rgba(99,102,241,.45);
    }

    .brand-name { color: #FFFFFF; font-weight: 800; font-size: 18px; }
    .brand-subtitle { color: #A5B4FC; font-size: 12px; }

    .status-dot {
        display: inline-block;
        width: 8px;
        height: 8px;
        border-radius: 50%;
        background: #22C55E;
        box-shadow: 0 0 8px #22C55E;
        margin-right: 6px;
    }

    .source-card {
        background: linear-gradient(135deg, #17213A, #111827);
        border: 1px solid rgba(129,140,248,.25);
        border-radius: 12px;
        padding: 14px;
        margin: 8px 0;
        color: #E5E7EB;
        transition: all .3s ease;
    }

    .source-card:hover {
        transform: translateX(5px);
        border-color: #818CF8;
        box-shadow: 0 5px 18px rgba(99,102,241,.15);
    }

    .document-card {
        background: linear-gradient(145deg, #1E293B, #111827);
        border: 1px solid rgba(129,140,248,.22);
        border-radius: 15px;
        padding: 16px;
        margin-bottom: 12px;
        transition: all .3s ease;
    }

    .document-card:hover {
        transform: translateY(-4px);
        border-color: #818CF8;
        box-shadow: 0 10px 25px rgba(99,102,241,.15);
    }

    .analytics-card {
        background: #111827;
        border: 1px solid rgba(129,140,248,.2);
        border-radius: 15px;
        padding: 18px;
    }

    .bar-track {
        width: 100%;
        height: 10px;
        background: #1E293B;
        border-radius: 10px;
        overflow: hidden;
    }

    .bar-fill {
        height: 100%;
        background: linear-gradient(90deg, #4F46E5, #A855F7);
        border-radius: 10px;
    }

    .small-muted { color: #94A3B8; font-size: 12px; }

    /* ================= PROGRESS / CHECKBOX ================= */
    .stProgress > div > div > div {
        background: linear-gradient(90deg, #4F46E5, #A855F7);
        border-radius: 10px;
    }

    .stCheckbox label {
        color: #E5E7EB !important;
    }

    /* ================= SCROLLBAR ================= */
    ::-webkit-scrollbar { width: 8px; height: 8px; }
    ::-webkit-scrollbar-track { background: #0B1120; }
    ::-webkit-scrollbar-thumb { background: #4F46E5; border-radius: 10px; }
    ::-webkit-scrollbar-thumb:hover { background: #818CF8; }

    /* ================= RESPONSIVE ================= */
    @media (max-width: 768px) {
        .block-container { padding: 1rem; }
    }

    /* ================= ACCESSIBILITY ================= */
    @media (prefers-reduced-motion: reduce) {
        *, *::before, *::after {
            animation-duration: .01ms !important;
            animation-iteration-count: 1 !important;
            transition-duration: .01ms !important;
        }
    }
    </style>
    """