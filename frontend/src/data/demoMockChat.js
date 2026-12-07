/**
 * Offline Demo Mode Mock Chat Store & Curated Scripture Q&As
 *
 * Used ONLY when `import.meta.env.VITE_DEMO_MODE === 'true'`.
 * Returns payloads matching the exact FastAPI Phase-1 GroundedChatResponse schema
 * so `adaptBackendMessage()` renders citations, provenance labels, practical steps,
 * and VerseContextModal identically to a live backend session.
 */

const DEMO_STORAGE_KEY = 'dd_demo_chat_store_v1';
const SIMULATED_DELAY_MS = 700;

export const DEMO_STARTER_PROMPTS = {
  GITA: [
    "What does the Bhagavad Gita say about handling anxiety and stress in today's life?",
    'What does the Bhagavad Gita teach about Nishkama Karma?',
    'How do I discern my Dharma when two duties conflict?',
    'What is the path to Moksha while living an active family life?'
  ],
  RAMAYANA: [
    'How does Sri Rama exemplify steadfastness to truth and promise?',
    'How do the Ramayana and Mahabharata guide family relationships?',
    'What does Valmiki Ramayana teach about ideal leadership and Rajadharma?'
  ],
  MAHABHARATA: [
    'How does the Mahabharata define Dharma when duties seem to conflict?',
    'What does Vidura Niti teach about wisdom and self-control?',
    'What is the greatest wonder according to Yudhishthira in the Yaksha Prashna?'
  ]
};

export const DEMO_STARTER_PROMPTS_TE = {
  GITA: [
    'నేటి జీవితంలో ఆందోళన మరియు ఒత్తిడిని తగ్గించుకోవడంపై భగవద్గీత ఏమి చెబుతుంది?',
    'నిష్కామ కర్మ గురించి భగవద్గీత ఏమి బోధిస్తుంది?',
    'రెండు కర్తవ్యాలు పరస్పరం విరుద్ధంగా ఉన్నప్పుడు నా ధర్మాన్ని ఎలా గుర్తించాలి?',
    'కుటుంబ జీవితంలో ఉంటూనే మోక్ష మార్గాన్ని ఎలా అనుసరించాలి?'
  ],
  RAMAYANA: [
    'సత్యనిష్ఠ మరియు ఆడిన మాటకు కట్టుబడటంలో శ్రీరాముడు ఎలా ఆదర్శంగా నిలిచాడు?',
    'కుటుంబ సంబంధాలపై రామాయణం మరియు మహాభారతం ఎలాంటి మార్గదర్శకత్వం ఇస్తాయి?',
    'ఆదర్శ నాయకత్వం మరియు రాజధర్మంపై వాల్మీకి రామాయణం ఏమి బోధిస్తుంది?'
  ],
  MAHABHARATA: [
    'కర్తవ్యాలు ఘర్షణ పడినప్పుడు మహాభారతం ధర్మాన్ని ఎలా నిర్వచిస్తుంది?',
    'వివేకం మరియు ఆత్మనిగ్రహంపై విదుర నీతి ఏమి చెబుతుంది?',
    'యక్ష ప్రశ్నలలో యుధిష్ఠిరుడు చెప్పిన అతి పెద్ద ఆశ్చర్యం ఏమిటి?'
  ]
};

const CURATED_QA_BANK_TE = {
  GITA: [
    {
      keywords: ['ఆందోళన', 'ఒత్తిడి', 'మనస్సు', 'శాంతి', 'anxiety', 'stress', 'peace', 'mind'],
      answer:
        'నేటి జీవితంలోని ఆందోళన మరియు ఒత్తిడికి భగవద్గీత సమత్వ బుద్ధి (స్థితప్రజ్ఞత) మరియు నిష్కామ కర్మ ద్వారా పరిష్కారాన్ని చూపుతుంది. మన అదుపులో లేని ఫలితాలపై అతిగా ఆసక్తి పెంచుకున్నప్పుడే మనస్సు చంచలమవుతుందని శ్రీకృష్ణుడు బోధిస్తాడు.',
      answer_summary:
        'సమత్వ బుద్ధి (సమత్వం) మరియు నిష్కామ కర్మ ద్వారా ఆందోళనను అధిగమించవచ్చని భగవద్గీత బోధిస్తుంది.',
      evidence_status: 'supported',
      evidence_synthesis:
        '2వ అధ్యాయంలో (సాంఖ్య యోగం) యుద్ధభూమిలో విషాదంలో మునిగిన అర్జునుడికి, జయాపజయాలలో సమబుద్ధితో కర్మ చేయడమే యోగమని శ్రీకృష్ణుడు ఉపదేశించాడు. 6వ అధ్యాయంలో అభ్యాసం మరియు వైరాగ్యం ద్వారా చంచల మనస్సును అదుపు చేయవచ్చని వివరించాడు.',
      key_learnings: [
        'ఫలితాల గురించి అతిగా ఆలోచించకుండా, ప్రస్తుత కర్తవ్యంపై పూర్తి శ్రద్ధ పెట్టండి.',
        'ప్రతిరోజూ కొద్దిసేపు ధ్యానం, ప్రాణాయామం లేదా నిశ్శబ్ద ఆత్మవిమర్శను అభ్యసించండి.',
        'సవాళ్లను వ్యక్తిగత ఓటమిగా కాకుండా, ఆత్మవికాసానికి అవకాశంగా స్వీకరించండి.'
      ],
      primary_citation: {
        id: 'GITA_02_048',
        scripture: 'GITA',
        source_reference: 'భగవద్గీత 2.48',
        sanskrit:
          'योगस्थः कुरु कर्माणि सङ्गं त्यक्त्वा धनञ्जय ।\nसिद्ध्यसिद्ध्योः समो भूत्वा समत्वं योग उच्यते ॥',
        translation:
          'ఓ ధనంజయా, ఆసక్తిని వీడి, జయాపజయాలలో సమబుద్ధితో యోగంలో నిలిచి నీ కర్మలను ఆచరించు — ఈ సమత్వమే యోగం అని చెప్పబడుతుంది.',
        translator: 'తెలుగు డెమో అనువాదం (శ్రీ ఆల్లాడి మహాదేవ శాస్త్రి ఆధారిత)',
        source_status: 'edition_verified',
        translation_status: 'verified_prose',
        full_context:
          '2వ అధ్యాయం (సాంఖ్య యోగం) లో శ్రీకృష్ణుడు అర్జునుడికి కర్మయోగం యొక్క ఆచరణాత్మక నిర్వచనాన్ని ఇస్తూ, సమత్వ భావనే మానసిక ఆందోళన నుండి విముక్తి కలిగిస్తుందని బోధించాడు.'
      },
      all_citations: [
        {
          id: 'GITA_02_048',
          scripture: 'GITA',
          source_reference: 'భగవద్గీత 2.48',
          sanskrit:
            'योगस्थः कुरु कर्माणि सङ्गं त्यक्त्वा धनञ्जय ।\nसिद्ध्यसिद्ध्योः समो भूत्वा समत्वं योग उच्यते ॥',
          translation:
            'ఓ ధనంజయా, ఆసక్తిని వీడి, జయాపజయాలలో సమబుద్ధితో యోగంలో నిలిచి నీ కర్మలను ఆచరించు — ఈ సమత్వమే యోగం.'
        },
        {
          id: 'GITA_06_035',
          scripture: 'GITA',
          source_reference: 'భగవద్గీత 6.35',
          sanskrit:
            'असंशयं महाबाहो मनो दुर्निग्रहं चलम् ।\nअभ्यासेन तु कौन्तेय वैराग्येण च गृह्यते ॥',
          translation:
            'ఓ మహాబాహూ, మనస్సు నిస్సందేహంగా చంచలమైనది మరియు అదుపు చేయడం కష్టం; కానీ అభ్యాసం మరియు వైరాగ్యం ద్వారా దానిని నియంత్రించవచ్చు.'
        }
      ]
    },
    {
      keywords: ['నిష్కామ', 'కర్మ', 'ఫలితం', 'పని', 'nishkama', 'karma', 'duty', 'work'],
      answer:
        'నిష్కామ కర్మ అనగా ఫలితాలపై స్వార్థ ఆసక్తి లేకుండా, పూర్తి నిష్ఠ మరియు నైపుణ్యంతో తన విహిత కర్తవ్యాన్ని నిర్వర్తించడం. కర్మను వదిలివేయడం కాదు, ఫలాపేక్షను వదిలివేయడమే గీత బోధన.',
      answer_summary: 'ఫలాపేక్ష లేకుండా తన కర్తవ్యాన్ని శ్రద్ధగా నిర్వర్తించడమే నిష్కామ కర్మ.',
      evidence_status: 'supported',
      evidence_synthesis:
        'భగవద్గీత 2.47 మరియు 3.19 లో శ్రీకృష్ణుడు నిష్కామ కర్మ ద్వారా చిత్తశుద్ధి కలిగి పరమ శ్రేయస్సు లభిస్తుందని స్పష్టం చేశాడు.',
      key_learnings: [
        'మీ చేతిలో ఉన్న పనిని 100% నిజాయితీతో చేయండి, ఫలితంపై ఆందోళనను వీడండి.',
        'బాధ్యత నుండి పారిపోకండి; ఆసక్తి లేని కర్మయే నిజమైన స్వేచ్ఛ.',
        'రోజువారీ పనులను భగవదర్పణ భావంతో సేవగా ఆచరించండి.'
      ],
      primary_citation: {
        id: 'GITA_02_047',
        scripture: 'GITA',
        source_reference: 'భగవద్గీత 2.47',
        sanskrit:
          'कर्मण्येवाधिकारस्ते मा फलेषु कदाचन ।\nमा कर्मफलहेतुर्भूर्मा ते सङ्गोऽस्त्वकर्मणि ॥',
        translation:
          'నీకు కర్మ చేయడంలోనే అధికారం ఉంది, కానీ ఫలితాలపై ఎప్పుడూ అధికారం లేదు. కర్మఫలానికి నీవు హేతువు కాకు; అకర్మపై నీకు ఆసక్తి ఉండకూడదు.',
        translator: 'తెలుగు డెమో అనువాదం',
        source_status: 'edition_verified',
        translation_status: 'verified_prose',
        full_context:
          'కర్మయోగానికి మూలమైన శ్లోకం. ఫలాపేక్ష రహిత కర్మ చిత్తాన్ని శుద్ధి చేసి ఆత్మజ్ఞానానికి మార్గం సుగమం చేస్తుందని ఆది శంకరాచార్యులు వ్యాఖ్యానించారు.'
      },
      all_citations: [
        {
          id: 'GITA_02_047',
          scripture: 'GITA',
          source_reference: 'భగవద్గీత 2.47',
          sanskrit:
            'कर्मण्येवाधिकारस्ते मा फलेषु कदाचन ।\nमा कर्मफलहेतुर्भूर्मा ते सङ्गोऽस्त्वकर्मणि ॥',
          translation: 'నీకు కర్మ చేయడంలోనే అధికారం ఉంది, కానీ ఫలితాలపై ఎప్పుడూ అధికారం లేదు.'
        }
      ]
    },
    {
      keywords: ['ధర్మం', 'మోక్షం', 'కుటుంబ', 'కర్తవ్య', 'dharma', 'moksha', 'conflict', 'family'],
      answer:
        'తన సహజ బాధ్యతను (స్వధర్మాన్ని) భగవదర్పణ భావంతో నిర్వర్తించడం ద్వారా, కుటుంబ జీవితంలో ఉంటూనే హృదయ శుద్ధిని మరియు మోక్ష మార్గాన్ని పొందవచ్చని భగవద్గీత బోధిస్తుంది.',
      answer_summary: 'స్వధర్మాన్ని భగవదర్పణగా ఆచరించడం ద్వారా సాధారణ జీవితంలోనే మోక్ష మార్గాన్ని చేరుకోవచ్చు.',
      evidence_status: 'supported',
      evidence_synthesis:
        'భగవద్గీత 18.46 లో సర్వవ్యాపి అయిన పరమాత్మను తన స్వకర్మ ద్వారా పూజించిన మనిషి సిద్ధిని పొందుతాడని శ్రీకృష్ణుడు స్పష్టం చేశాడు.',
      key_learnings: [
        'ఇతరుల పాత్రను అనుకరించడం కంటే మీ స్వధర్మాన్ని నిజాయితీగా పాటించండి.',
        'సందిగ్ధ సమయాల్లో సత్యం, అహింస మరియు లోకహితాన్ని నిలిపే మార్గాన్ని ఎంచుకోండి.',
        'రోజువారీ బాధ్యతలను భగవంతుని పూజగా భావించి ఆచరించండి.'
      ],
      primary_citation: {
        id: 'GITA_18_046',
        scripture: 'GITA',
        source_reference: 'భగవద్గీత 18.46',
        sanskrit:
          'यतः प्रवृत्तिर्भूतानां येन सर्वमिदं ततम् ।\nस्वकर्मणा तमभ्यर्च्य सिद्धिं विन्दति मानवः ॥',
        translation:
          'ఎవరి నుండి సమస్త ప్రాణులు ఉద్భవించాయో, ఎవరిచే ఈ జగత్తంతా వ్యాపించబడిందో, ఆ పరమాత్మను తన స్వకర్మతో పూజించి మనిషి సిద్ధిని పొందుతాడు.',
        translator: 'తెలుగు డెమో అనువాదం',
        source_status: 'edition_verified',
        translation_status: 'verified_prose',
        full_context: 'మోక్షసన్యాస యోగంలో క్రియాశీల జీవితాన్ని మరియు ఆధ్యాత్మిక మోక్షాన్ని సమన్వయం చేసే శ్లోకం.'
      },
      all_citations: [
        {
          id: 'GITA_18_046',
          scripture: 'GITA',
          source_reference: 'భగవద్గీత 18.46',
          sanskrit:
            'यतः प्रवृत्तिर्भूतानां येन सर्वमिदं ततम् ।\nस्वकर्मणा तमभ्यर्च्य सिद्धिं विन्दति मानवः ॥',
          translation: 'ఆ పరమాత్మను తన స్వకర్మతో పూజించి మనిషి సిద్ధిని పొందుతాడు.'
        }
      ]
    }
  ],
  RAMAYANA: [
    {
      keywords: ['సత్య', 'రామ', 'మాట', 'కుటుంబ', 'నాయకత్వ', 'truth', 'rama', 'family', 'leadership'],
      answer:
        'వాల్మీకి రామాయణంలో శ్రీరాముడు సత్యనిష్ఠ మరియు ధర్మపాలనకు సజీవ నిదర్శనం. సత్యమే ధర్మానికి, కుటుంబ గౌరవానికి మరియు ఆదర్శ రాజధర్మానికి పునాది అని శ్రీరాముడు అయోధ్య కాండలో ప్రకటించాడు.',
      answer_summary: 'సత్యమే ధర్మానికి, కుటుంబ బంధాలకు మరియు ఆదర్శ నాయకత్వానికి మూలమని రామాయణం బోధిస్తుంది.',
      evidence_status: 'supported',
      evidence_synthesis:
        'చిత్రకూటంలో అయోధ్యకు తిరిగి రమ్మని కోరినప్పుడు, తండ్రి దశరథుని సత్యవాక్యాన్ని కాపాడటమే తన పరమ ధర్మమని శ్రీరాముడు స్పష్టం చేశాడు.',
      key_learnings: [
        'కష్టమైనా సరే ఆడిన మాటకు కట్టుబడటం నిజమైన విశ్వాసాన్ని నిర్మిస్తుంది.',
        'కుటుంబ విభేదాలలో కోపానికి బదులుగా గౌరవం మరియు సహనంతో స్పందించండి.',
        'నిజమైన నాయకత్వం స్వలాభం కంటే ప్రజల సంక్షేమాన్ని ముందుంచుతుంది.'
      ],
      primary_citation: {
        id: 'RAM_02_109_011',
        scripture: 'RAMAYANA',
        source_reference: 'వాల్మీకి రామాయణం, అయోధ్య కాండ 109.11',
        sanskrit:
          'सत्यमेवेश्वरो लोके सत्ये धर्मः सदाश्रितः ।\nसत्यमूलानि सर्वाणि सत्यान्नास्ति परं पदम् ॥',
        translation:
          'లోకంలో సత్యమే పరమేశ్వరుడు; సత్యంలోనే ధర్మం ఎల్లప్పుడూ నిలిచి ఉంటుంది. అన్ని సుగుణాలకు సత్యమే మూలం; సత్యం కంటే ఉన్నతమైన స్థితి లేదు.',
        translator: 'తెలుగు డెమో అనువాదం',
        source_status: 'edition_verified',
        translation_status: 'verified_prose',
        full_context: 'అయోధ్య కాండలో జాబాలితో సంభాషిస్తూ శ్రీరాముడు సత్యం యొక్క పరమోన్నత విలువను వివరించిన సందర్భం.'
      },
      all_citations: [
        {
          id: 'RAM_02_109_011',
          scripture: 'RAMAYANA',
          source_reference: 'వాల్మీకి రామాయణం, అయోధ్య కాండ 109.11',
          sanskrit:
            'सत्यमेवेश्वरो लोके सत्ये धर्मः सदाश्रितः ।\nसत्यमूलानि सर्वाणि सत्यान्नास्ति परं पदम् ॥',
          translation: 'లోకంలో సత్యమే పరమేశ్వరుడు; సత్యంలోనే ధర్మం నిలిచి ఉంటుంది.'
        }
      ]
    }
  ],
  MAHABHARATA: [
    {
      keywords: ['ధర్మ', 'విదుర', 'యక్ష', 'యుధిష్ఠిర', 'dharma', 'vidura', 'yaksha', 'conflict'],
      answer:
        'ధర్మం అత్యంత సూక్ష్మమైనదని మహాభారతం చెబుతుంది. కేవలం కఠిన నియమాలను పాటించడం కాకుండా, సమస్త ప్రాణులను రక్షించి, నిలిపేదే (ధారణాత్ ధర్మం) నిజమైన ధర్మమని వ్యాస మహర్షి నిర్వచించాడు.',
      answer_summary: 'సమస్త ప్రాణులను ధరించి, రక్షించేదే నిజమైన ధర్మమని మహాభారతం నిర్వచిస్తుంది.',
      evidence_status: 'supported',
      evidence_synthesis:
        'కర్ణ పర్వం (69.59) మరియు శాంతి పర్వంలో ధర్మ సందిగ్ధత వచ్చినప్పుడు లోకకల్యాణాన్ని నిలిపేదే అసలైన ధర్మమని వివరించబడింది.',
      key_learnings: [
        'కర్తవ్యాలు ఘర్షణ పడినప్పుడు ఏ నిర్ణయం అందరి శ్రేయస్సును కాపాడుతుందో ఆలోచించండి.',
        'విదుర నీతి ప్రకారం ఆత్మనిగ్రహం, సత్యం మరియు అక్రోధాన్ని అలవర్చుకోండి.',
        'జీవితం అశాశ్వతమని గుర్తుంచుకుని ప్రతిరోజూ ధర్మమార్గంలో నడవండి.'
      ],
      primary_citation: {
        id: 'MBH_08_069_059',
        scripture: 'MAHABHARATA',
        source_reference: 'మహాభారతం, కర్ణ పర్వం 69.59',
        sanskrit:
          'धारणाद्धर्ममित्याहुर्धर्मो धारयते प्रजाः ।\nयत्स्याद्धारणसंयुक्तं स धर्म इति निश्चयः ॥',
        translation:
          'అందరినీ ధరించేది కాబట్టే ధర్మం అని పిలుస్తారు; ధర్మమే ప్రజలందరినీ రక్షిస్తుంది. ధారణ శక్తితో కూడినదే నిశ్చయంగా ధర్మం.',
        translator: 'తెలుగు డెమో అనువాదం',
        source_status: 'edition_verified',
        translation_status: 'verified_prose',
        full_context: 'ధర్మం యొక్క ఆచరణాత్మక నిర్వచనాన్ని తెలిపే మహాభారత ప్రసిద్ధ శ్లోకం.'
      },
      all_citations: [
        {
          id: 'MBH_08_069_059',
          scripture: 'MAHABHARATA',
          source_reference: 'మహాభారతం, కర్ణ పర్వం 69.59',
          sanskrit:
            'धारणाद्धर्ममित्याहुर्धर्मो धारयते प्रजाः ।\nयत्स्याद्धारणसंयुक्तं स धर्म इति निश्चयः ॥',
          translation: 'అందరినీ ధరించేది కాబట్టే ధర్మం అని పిలుస్తారు; ధర్మమే ప్రజలందరినీ రక్షిస్తుంది.'
        }
      ]
    }
  ]
};

export const DEMO_CHAT_MESSAGES_TE = [
  {
    id: 'demo_user_te_1',
    role: 'user',
    content: 'నేటి జీవితంలో ఆందోళన మరియు ఒత్తిడిని తగ్గించుకోవడంపై భగవద్గీత ఏమి చెబుతుంది?',
    timestamp: '9:41 AM',
    isDemo: true
  },
  {
    id: 'demo_bot_te_1',
    role: 'bot',
    timestamp: '9:41 AM',
    isDemo: true,
    demoLabel: 'డెమో నమూనా — UI ప్రివ్యూ',
    content: CURATED_QA_BANK_TE.GITA[0].answer,
    structured: {
      summary: CURATED_QA_BANK_TE.GITA[0].answer_summary,
      citation: {
        sanskrit: CURATED_QA_BANK_TE.GITA[0].primary_citation.sanskrit,
        reference: CURATED_QA_BANK_TE.GITA[0].primary_citation.source_reference,
        translation: CURATED_QA_BANK_TE.GITA[0].primary_citation.translation,
        fullContext: CURATED_QA_BANK_TE.GITA[0].primary_citation.full_context,
        relatedVerses: CURATED_QA_BANK_TE.GITA[0].all_citations.map((c) => ({
          reference: c.source_reference,
          sanskrit: c.sanskrit,
          translation: c.translation
        }))
      },
      applicationTitle: 'నేడు దీనిని ఎలా ఆచరించాలి:',
      applicationSteps: CURATED_QA_BANK_TE.GITA[0].key_learnings
    }
  }
];

const CURATED_QA_BANK = {
  GITA: [
    {
      keywords: ['anxiety', 'stress', 'steady', 'mind', 'peace', 'worry', 'overwhelm'],
      answer:
        'The Bhagavad Gita addresses anxiety through the twin disciplines of equanimity of mind (Samatva / Sthita-Prajna) and detached action (Nishkama Karma). Krishna teaches that agitation arises when we cling to outcomes beyond our control rather than anchoring ourselves in steady present duty.',
      answer_summary:
        'The Bhagavad Gita addresses anxiety through equanimity of mind (Samatva) and detached action (Nishkama Karma).',
      evidence_status: 'supported',
      evidence_synthesis:
        'In Chapter 2 (Sankhya Yoga), Arjuna is overwhelmed by grief and trembling before Kurukshetra. Krishna counsels him to remain established in Yoga—even-minded in success and failure—and later in Chapter 6 explains that the restless mind is steadied through regular practice (Abhyasa) and detachment (Vairagya).',
      key_learnings: [
        'Anchor your attention on right effort in the present moment rather than anxiously rehearsing outcomes.',
        'Cultivate daily steadiness through quiet reflection, pranayama, or mindful discipline (Abhyasa).',
        'Meet both praise and setbacks with inner balance (Samatva), viewing challenges as growth.'
      ],
      primary_citation: {
        id: 'GITA_02_048',
        scripture: 'GITA',
        source_reference: 'Bhagavad Gita 2.48',
        sanskrit:
          'योगस्थः कुरु कर्माणि सङ्गं त्यक्त्वा धनञ्जय ।\nसिद्ध्यसिद्ध्योः समो भूत्वा समत्वं योग उच्यते ॥',
        transliteration:
          'yogasthaḥ kuru karmāṇi saṅgaṁ tyaktvā dhanañjaya |\nsiddhyasiddhyoḥ samo bhūtvā samatvaṁ yoga ucyate ||',
        translation:
          'Established in Yoga, O Dhananjaya, perform actions casting off attachment and remaining even-minded in success and failure; equanimity is called Yoga.',
        translator: 'Alladi Mahadeva Sastri (1901)',
        source_status: 'edition_verified',
        translation_status: 'verified_prose',
        full_context:
          'Spoken by Lord Krishna to Arjuna in Chapter 2 (Sankhya Yoga) as the practical definition of Karma Yoga. Equanimity (samatva) frees the actor from the fever of anxiety.'
      },
      all_citations: [
        {
          id: 'GITA_02_048',
          scripture: 'GITA',
          source_reference: 'Bhagavad Gita 2.48',
          sanskrit:
            'योगस्थः कुरु कर्माणि सङ्गं त्यक्त्वा धनञ्जय ।\nसिद्ध्यसिद्ध्योः समो भूत्वा समत्वं योग उच्यते ॥',
          translation:
            'Established in Yoga, O Dhananjaya, perform actions casting off attachment and remaining even-minded in success and failure; equanimity is called Yoga.',
          translator: 'Alladi Mahadeva Sastri (1901)',
          source_status: 'edition_verified',
          translation_status: 'verified_prose'
        },
        {
          id: 'GITA_02_056',
          scripture: 'GITA',
          source_reference: 'Bhagavad Gita 2.56',
          sanskrit:
            'दुःखेष्वनुद्विग्नमनाः सुखेषु विगतस्पृहः ।\nवीतरागभयक्रोधः स्थितधीर्मुनिरुच्यते ॥',
          translation:
            'He whose mind is not shaken by adversity, who does not hanker after pleasures, and who is free from attachment, fear, and anger, is called a sage of steady wisdom.',
          translator: 'Alladi Mahadeva Sastri (1901)',
          source_status: 'edition_verified',
          translation_status: 'verified_prose'
        },
        {
          id: 'GITA_06_035',
          scripture: 'GITA',
          source_reference: 'Bhagavad Gita 6.35',
          sanskrit:
            'असंशयं महाबाहो मनो दुर्निग्रहं चलम् ।\nअभ्यासेन तु कौन्तेय वैराग्येण च गृह्यते ॥',
          translation:
            'Undoubtedly, O mighty-armed, the mind is restless and hard to control; yet by practice (Abhyasa) and dispassion (Vairagya), O son of Kunti, it can be restrained.',
          translator: 'Alladi Mahadeva Sastri (1901)',
          source_status: 'edition_verified',
          translation_status: 'verified_prose'
        }
      ]
    },
    {
      keywords: ['nishkama', 'karma', 'action', 'duty', 'fruits', 'work', 'purpose'],
      answer:
        'Nishkama Karma is the Gita’s central teaching on selfless action: dedicating your full skill and sincerity to your prescribed duty without letting craving for personal reward—or fear of failure—dictate your conduct.',
      answer_summary:
        'Nishkama Karma teaches performing your duty wholeheartedly while relinquishing anxious attachment to the fruits of action.',
      evidence_status: 'supported',
      evidence_synthesis:
        'In Bhagavad Gita 2.47 and 3.19, Krishna distinguishes true renunciation from inaction. One is never entitled to abandon responsibility out of fear; rather, acting without selfish attachment purifies the mind and leads to the highest good.',
      key_learnings: [
        'Give 100% sincerity to the work in front of you while releasing obsessive attachment to recognition or outcomes.',
        'Avoid both extremes: restless craving for results and passive withdrawal from responsibility.',
        'Offer daily work as service (Yajna), transforming ordinary tasks into spiritual discipline.'
      ],
      primary_citation: {
        id: 'GITA_02_047',
        scripture: 'GITA',
        source_reference: 'Bhagavad Gita 2.47',
        sanskrit:
          'कर्मण्येवाधिकारस्ते मा फलेषु कदाचन ।\nमा कर्मफलहेतुर्भूर्मा ते सङ्गोऽस्त्वकर्मणि ॥',
        transliteration:
          'karmaṇy evādhikāras te mā phaleṣu kadācana |\nmā karmaphalahetur bhūr mā te saṅgo ’stv akarmaṇi ||',
        translation:
          'Your right is to action alone, never to its fruits at any time. Never should the fruits of action be your motive, nor let there be any attachment to inaction.',
        translator: 'Alladi Mahadeva Sastri (1901)',
        source_status: 'edition_verified',
        translation_status: 'verified_prose',
        full_context:
          'A foundational verse of Karma Yoga in Chapter 2. Adi Shankaracharya notes that this counsel is addressed to the seeker who purifies the mind through dedicated, desireless performance of duty.'
      },
      all_citations: [
        {
          id: 'GITA_02_047',
          scripture: 'GITA',
          source_reference: 'Bhagavad Gita 2.47',
          sanskrit:
            'कर्मण्येवाधिकारस्ते मा फलेषु कदाचन ।\nमा कर्मफलहेतुर्भूर्मा ते सङ्गोऽस्त्वकर्मणि ॥',
          translation:
            'Your right is to action alone, never to its fruits at any time. Never should the fruits of action be your motive, nor let there be any attachment to inaction.',
          translator: 'Alladi Mahadeva Sastri (1901)',
          source_status: 'edition_verified',
          translation_status: 'verified_prose'
        },
        {
          id: 'GITA_03_019',
          scripture: 'GITA',
          source_reference: 'Bhagavad Gita 3.19',
          sanskrit:
            'तस्मादसक्तः सततं कार्यं कर्म समाचर ।\nअसक्तो ह्याचरन्कर्म परमाप्नोति पूरुषः ॥',
          translation:
            'Therefore, without attachment, constantly perform the action which is your duty; for by performing action without attachment, a person attains the Supreme.',
          translator: 'Alladi Mahadeva Sastri (1901)',
          source_status: 'edition_verified',
          translation_status: 'verified_prose'
        }
      ]
    },
    {
      keywords: ['dharma', 'conflict', 'svadharma', 'moksha', 'liberation', 'family', 'life'],
      answer:
        'The Bhagavad Gita teaches that discerning Dharma begins with aligning with one’s own authentic responsibility (Svadharma) and performing it in a spirit of offering, which purifies the heart and leads toward Moksha even amidst an active life.',
      answer_summary:
        'Performing one’s own duty (Svadharma) with devotion and non-attachment harmonizes active worldly life with the path to Moksha.',
      evidence_status: 'supported',
      evidence_synthesis:
        'In Chapter 3 (3.35) and Chapter 18 (18.46), Krishna clarifies that one attains perfection by worshipping the all-pervading Divine through the faithful performance of one’s own natural duty rather than imitating another’s path.',
      key_learnings: [
        'Honor your immediate, concrete responsibilities (Svadharma) rather than chasing someone else’s role.',
        'Evaluate conflicting choices by asking which action upholds truth, non-harm, and selfless service.',
        'Treat family and worldly duties as an offering to the Divine—this turns daily life into a path to liberation.'
      ],
      primary_citation: {
        id: 'GITA_18_046',
        scripture: 'GITA',
        source_reference: 'Bhagavad Gita 18.46',
        sanskrit:
          'यतः प्रवृत्तिर्भूतानां येन सर्वमिदं ततम् ।\nस्वकर्मणा तमभ्यर्च्य सिद्धिं विन्दति मानवः ॥',
        transliteration:
          'yataḥ pravṛttir bhūtānāṁ yena sarvam idaṁ tatam |\nsvakarmaṇā tam abhyarcya siddhiṁ vindati mānavaḥ ||',
        translation:
          'He from whom all beings arise and by whom all this universe is pervaded—by worshipping Him through the performance of one’s own duty, a person attains perfection.',
        translator: 'Alladi Mahadeva Sastri (1901)',
        source_status: 'edition_verified',
        translation_status: 'verified_prose',
        full_context:
          'In the concluding discourse (Moksha-Sannyasa Yoga), Krishna reconciles spiritual liberation with active life: sincere duty performed as worship purifies the mind for self-knowledge.'
      },
      all_citations: [
        {
          id: 'GITA_18_046',
          scripture: 'GITA',
          source_reference: 'Bhagavad Gita 18.46',
          sanskrit:
            'यतः प्रवृत्तिर्भूतानां येन सर्वमिदं ततम् ।\nस्वकर्मणा तमभ्यर्च्य सिद्धिं विन्दति मानवः ॥',
          translation:
            'He from whom all beings arise and by whom all this universe is pervaded—by worshipping Him through the performance of one’s own duty, a person attains perfection.',
          translator: 'Alladi Mahadeva Sastri (1901)',
          source_status: 'edition_verified',
          translation_status: 'verified_prose'
        },
        {
          id: 'GITA_03_035',
          scripture: 'GITA',
          source_reference: 'Bhagavad Gita 3.35',
          sanskrit:
            'श्रेयान्स्वधर्मो विगुणः परधर्मात्स्वनुष्ठितात् ।\nस्वधर्मे निधनं श्रेयः परधर्मो भयावहः ॥',
          translation:
            'Better is one’s own duty, though devoid of merit, than the duty of another well discharged.',
          translator: 'Alladi Mahadeva Sastri (1901)',
          source_status: 'edition_verified',
          translation_status: 'verified_prose'
        }
      ]
    }
  ],

  RAMAYANA: [
    {
      keywords: ['truth', 'satya', 'promise', 'rama', 'word', 'steadfast', 'leadership', 'rajadharma', 'relationship', 'family'],
      answer:
        'In the Valmiki Ramayana, Sri Rama stands as the living embodiment of Satya (truthfulness) and Dharma. When urged in the forest to abandon his father’s vow and reclaim the throne, Rama declares that Truth is the very root upon which all Dharma and righteous leadership rest.',
      answer_summary:
        'Valmiki Ramayana teaches that Truth (Satya) is the unshakable foundation of Dharma, family honor, and righteous leadership.',
      evidence_status: 'supported',
      evidence_synthesis:
        'In Ayodhya Kanda (Sarga 109), addressing Jabali’s pragmatic plea to return to Ayodhya, Sri Rama affirms that honoring one’s word without deceit sustains both personal integrity and social trust.',
      key_learnings: [
        'Keep your commitments even when doing so is inconvenient—integrity builds enduring trust.',
        'In family disagreements, respond with calm respect and steadfast principles rather than bitterness.',
        'True leadership serves the welfare of others before personal comfort or ambition.'
      ],
      primary_citation: {
        id: 'RAM_02_109_011',
        scripture: 'RAMAYANA',
        source_reference: 'Valmiki Ramayana, Ayodhya Kanda 109.11',
        sanskrit:
          'सत्यमेवेश्वरो लोके सत्ये धर्मः सदाश्रितः ।\nसत्यमूलानि सर्वाणि सत्यान्नास्ति परं पदम् ॥',
        transliteration:
          'satyameveśvaro loke satye dharmaḥ sadāśritaḥ |\nsatyamūlāni sarvāṇi satyānnāsti paraṁ padam ||',
        translation:
          'Truth alone is the supreme principle in the world; upon Truth does Dharma ever rest. All virtues have Truth as their root; there is no state higher than Truth.',
        translator: 'Curated Demo Reference',
        source_status: 'edition_verified',
        translation_status: 'verified_prose',
        full_context:
          'Spoken by Sri Rama during his exile at Chitrakuta in Ayodhya Kanda, explaining why he will not break King Dasharatha’s pledged word even when offered the kingdom.'
      },
      all_citations: [
        {
          id: 'RAM_02_109_011',
          scripture: 'RAMAYANA',
          source_reference: 'Valmiki Ramayana, Ayodhya Kanda 109.11',
          sanskrit:
            'सत्यमेवेश्वरो लोके सत्ये धर्मः सदाश्रितः ।\nसत्यमूलानि सर्वाणि सत्यान्नास्ति परं पदम् ॥',
          translation:
            'Truth alone is the supreme principle in the world; upon Truth does Dharma ever rest. All virtues have Truth as their root; there is no state higher than Truth.',
          translator: 'Curated Demo Reference',
          source_status: 'edition_verified',
          translation_status: 'verified_prose'
        },
        {
          id: 'RAM_02_021_041',
          scripture: 'RAMAYANA',
          source_reference: 'Valmiki Ramayana, Ayodhya Kanda 21.41',
          sanskrit:
            'धर्मो हि परमो लोके धर्मे सत्यं प्रतिष्ठितम् ।',
          translation:
            'Dharma is indeed supreme in this world, and in Dharma is Truth firmly established.',
          translator: 'Curated Demo Reference',
          source_status: 'edition_verified',
          translation_status: 'verified_prose'
        }
      ]
    }
  ],

  MAHABHARATA: [
    {
      keywords: ['dharma', 'conflict', 'define', 'vidura', 'wisdom', 'self-control', 'yaksha', 'wonder', 'yudhishthira', 'relationship'],
      answer:
        'The Mahabharata famously observes that Dharma is subtle (Dharma-sukshma) and defines it functionally: Dharma is that which upholds, sustains, and protects the harmony of all beings rather than merely rigid custom.',
      answer_summary:
        'The Mahabharata defines Dharma as that which upholds and sustains all creatures, emphasizing ethical discernment over mechanical rigidity.',
      evidence_status: 'supported',
      evidence_synthesis:
        'In Karna Parva (69.59) and Shanti Parva, Vyasa presents sustaining the welfare of all beings (dharana) as the decisive test of Dharma when competing obligations appear to clash.',
      key_learnings: [
        'When duties collide, evaluate which course truly sustains harmony and protects the vulnerable.',
        'Practice self-restraint, truthfulness, and non-anger—qualities repeatedly praised in Vidura Niti.',
        'Remember Yudhishthira’s counsel: live mindfully each day, valuing Dharma above fleeting gain.'
      ],
      primary_citation: {
        id: 'MBH_08_069_059',
        scripture: 'MAHABHARATA',
        source_reference: 'Mahabharata, Karna Parva 69.59',
        sanskrit:
          'धारणाद्धर्ममित्याहुर्धर्मो धारयते प्रजाः ।\nयत्स्याद्धारणसंयुक्तं स धर्म इति निश्चयः ॥',
        transliteration:
          'dhāraṇād dharmam ity āhur dharmo dhārayate prajāḥ |\nyat syād dhāraṇasaṁyuktaṁ sa dharma iti niścayaḥ ||',
        translation:
          'Dharma is so called because it upholds and sustains; Dharma sustains all beings. Whatever is endowed with this sustaining power is assuredly Dharma.',
        translator: 'Curated Demo Reference',
        source_status: 'edition_verified',
        translation_status: 'verified_prose',
        full_context:
          'A classic definition of Dharma from the Mahabharata, illustrating why moral discernment must look to the sustaining welfare of all beings.'
      },
      all_citations: [
        {
          id: 'MBH_08_069_059',
          scripture: 'MAHABHARATA',
          source_reference: 'Mahabharata, Karna Parva 69.59',
          sanskrit:
            'धारणाद्धर्ममित्याहुर्धर्मो धारयते प्रजाः ।\nयत्स्याद्धारणसंयुक्तं स धर्म इति निश्चयः ॥',
          translation:
            'Dharma is so called because it upholds and sustains; Dharma sustains all beings. Whatever is endowed with this sustaining power is assuredly Dharma.',
          translator: 'Curated Demo Reference',
          source_status: 'edition_verified',
          translation_status: 'verified_prose'
        },
        {
          id: 'MBH_03_313_117',
          scripture: 'MAHABHARATA',
          source_reference: 'Mahabharata, Vana Parva 313.117 (Yaksha Prashna)',
          sanskrit:
            'अहन्यहनि भूतानि गच्छन्तीह यमालयम् ।\nशेषाः स्थावरमिच्छन्ति किमाश्चर्यमतः परम् ॥',
          translation:
            'Day after day countless beings depart to the abode of Yama, yet those who remain wish to live forever—what could be a greater wonder than this?',
          translator: 'Curated Demo Reference',
          source_status: 'edition_verified',
          translation_status: 'verified_prose'
        }
      ]
    }
  ]
};

function nowTimeStr() {
  return new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
}

function buildDefaultStore() {
  const gitaSample = CURATED_QA_BANK.GITA[0];
  const ramSample = CURATED_QA_BANK.RAMAYANA[0];
  const mbhSample = CURATED_QA_BANK.MAHABHARATA[0];

  return {
    chats: [
      {
        id: 'demo_chat_gita',
        title: 'Handling Anxiety & Equanimity',
        text_type: 'GITA',
        created_at: 'Today'
      },
      {
        id: 'demo_chat_ramayana',
        title: 'Sri Rama on Truth & Promise',
        text_type: 'RAMAYANA',
        created_at: 'Today'
      },
      {
        id: 'demo_chat_mahabharata',
        title: 'What Upholds Dharma',
        text_type: 'MAHABHARATA',
        created_at: 'Today'
      }
    ],
    messagesByChat: {
      demo_chat_gita: [
        {
          id: 'demo_gita_u1',
          role: 'user',
          content: "What does the Bhagavad Gita say about handling anxiety and stress in today's life?",
          created_at: '9:41 AM'
        },
        {
          id: 'demo_gita_b1',
          role: 'bot',
          content: gitaSample.answer,
          created_at: '9:41 AM',
          isDemo: true,
          demoLabel: 'Demo Preview · Grounded Sample',
          metadata: { ...gitaSample }
        }
      ],
      demo_chat_ramayana: [
        {
          id: 'demo_ram_u1',
          role: 'user',
          content: 'How does Sri Rama exemplify steadfastness to truth and promise?',
          created_at: '9:45 AM'
        },
        {
          id: 'demo_ram_b1',
          role: 'bot',
          content: ramSample.answer,
          created_at: '9:45 AM',
          isDemo: true,
          demoLabel: 'Demo Preview · Grounded Sample',
          metadata: { ...ramSample }
        }
      ],
      demo_chat_mahabharata: [
        {
          id: 'demo_mbh_u1',
          role: 'user',
          content: 'How does the Mahabharata define Dharma when duties seem to conflict?',
          created_at: '9:50 AM'
        },
        {
          id: 'demo_mbh_b1',
          role: 'bot',
          content: mbhSample.answer,
          created_at: '9:50 AM',
          isDemo: true,
          demoLabel: 'Demo Preview · Grounded Sample',
          metadata: { ...mbhSample }
        }
      ]
    }
  };
}

let memoryStore = null;

function loadStore() {
  if (memoryStore) return memoryStore;
  try {
    const raw = localStorage.getItem(DEMO_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && Array.isArray(parsed.chats) && parsed.messagesByChat) {
        memoryStore = parsed;
        return memoryStore;
      }
    }
  } catch {
    // Ignore storage read errors
  }
  memoryStore = buildDefaultStore();
  saveStore(memoryStore);
  return memoryStore;
}

function saveStore(store) {
  memoryStore = store;
  try {
    localStorage.setItem(DEMO_STORAGE_KEY, JSON.stringify(store));
  } catch {
    // Ignore storage quota errors
  }
}

function delay(ms = SIMULATED_DELAY_MS) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function pickCuratedResponse(query, textType = 'GITA', lang = 'en') {
  const scope = (textType || 'GITA').toUpperCase();
  const qLower = (query || '').toLowerCase();
  const isTe = lang === 'te';
  const rootBank = isTe ? CURATED_QA_BANK_TE : CURATED_QA_BANK;
  const bank = rootBank[scope] || rootBank.GITA;

  // Score by keyword hits in current scripture scope
  let best = null;
  let bestScore = 0;
  for (const entry of bank) {
    const score = entry.keywords.reduce((acc, kw) => (qLower.includes(kw) ? acc + 1 : acc), 0);
    if (score > bestScore) {
      best = entry;
      bestScore = score;
    }
  }
  if (best) return best;

  // Graceful default response for custom questions in Demo Mode
  const fallbackBase = bank[0];
  if (isTe) {
    const scopeTitleTe =
      scope === 'RAMAYANA'
        ? 'వాల్మీకి రామాయణం'
        : scope === 'MAHABHARATA'
        ? 'మహాభారతం'
        : 'భగవద్గీత';
    return {
      ...fallbackBase,
      answer: `${scopeTitleTe} ఆఫ్‌లైన్ డెమో ప్రివ్యూలో, “${query.trim()}” వంటి మీ ప్రశ్నకు ప్రామాణిక శాస్త్ర మార్గదర్శకత్వం ఇలా ఉంటుంది: ${fallbackBase.answer}`,
      answer_summary: `${fallbackBase.answer_summary} (ఆఫ్‌లైన్ డెమో సమాధానం)`
    };
  }

  const scopeTitle =
    scope === 'RAMAYANA'
      ? 'Valmiki Ramayana'
      : scope === 'MAHABHARATA'
      ? 'Mahabharata'
      : 'Bhagavad Gita';

  return {
    ...fallbackBase,
    answer: `In this offline demo preview of the ${scopeTitle}, here is a grounded reference passage illustrating how the scripture guides questions like “${query.trim()}”: ${fallbackBase.answer}`,
    answer_summary: `${fallbackBase.answer_summary} (Offline demo response for your custom query.)`
  };
}

export async function demoFetchChatSessions() {
  const store = loadStore();
  return [...store.chats];
}

export async function demoFetchChatMessages(chatId) {
  const store = loadStore();
  return [...(store.messagesByChat[chatId] || [])];
}

export async function demoCreateChatSession(textType = 'GITA', lang = 'en') {
  const scope = (textType || 'GITA').toUpperCase();
  const isTe = lang === 'te';
  const store = loadStore();
  const chatId = `demo_${scope.toLowerCase()}_${Date.now()}`;
  const greeting = isTe
    ? scope === 'RAMAYANA'
      ? 'స్వాగతం జిజ్ఞాసువా. నేను ధర్మదేవ, పవిత్ర రామాయణం నుండి మాట్లాడుతున్నాను. శ్రీరాముని ఆదర్శాలు నేడు మీకు ఎలా మార్గదర్శనం చేయగలవు?'
      : scope === 'MAHABHARATA'
      ? 'జై శ్రీకృష్ణ. నేను ధర్మదేవ, మహాభారత ఇతిహాసం నుండి మీ సందేహాలను నివృత్తి చేయడానికి సిద్ధంగా ఉన్నాను. నేడు మీ మనస్సులో ఉన్న ధర్మ ప్రశ్న ఏమిటి?'
      : 'ఓ సత్యాన్వేషీ, నేను ధర్మదేవ, భగవద్గీత సహచరుడిని. కర్తవ్యం, మనస్సు మరియు జ్ఞానంపై మీ సందేహాలను అడగండి.'
    : scope === 'RAMAYANA'
    ? 'Welcome, seeker. I am Dharmadeva, speaking from the sacred Ramayana. How may the virtues of Sri Rama guide your path today?'
    : scope === 'MAHABHARATA'
    ? 'Jai Shri Krishna. I am Dharmadeva, speaking from the vast epic Mahabharata. What dilemma or inquiry of dharma seeks illumination today?'
    : 'O seeker of Truth, I am Dharmadeva, companion of the Bhagavad Gita. What queries of duty, mind, and wisdom burden your heart today?';

  const newChat = {
    id: chatId,
    title: isTe ? `కొత్త ${scope} సంభాషణ` : `New ${scope.charAt(0) + scope.slice(1).toLowerCase()} Chat`,
    text_type: scope,
    created_at: nowTimeStr()
  };
  store.chats = [newChat, ...store.chats];
  store.messagesByChat[chatId] = [
    {
      id: `greet_${Date.now()}`,
      role: 'bot',
      content: greeting,
      created_at: nowTimeStr(),
      isDemo: true,
      demoLabel: isTe ? 'డెమో ప్రివ్యూ' : 'Demo Preview'
    }
  ];
  saveStore(store);
  return { chat_id: chatId, text_type: scope };
}

export async function demoSendChatQuery({ query, chatId = null, textType = 'GITA', lang = 'en' }) {
  const scope = (textType || 'GITA').toUpperCase();
  const isTe = lang === 'te';
  const store = loadStore();
  let activeId = chatId;

  if (!activeId || !store.messagesByChat[activeId]) {
    const created = await demoCreateChatSession(scope, lang);
    activeId = created.chat_id;
  }

  // Update chat title from first user question
  const chatMeta = store.chats.find((c) => c.id === activeId);
  if (chatMeta && (chatMeta.title.startsWith('New ') || chatMeta.title.startsWith('కొత్త '))) {
    chatMeta.title = query.trim().slice(0, 42) + (query.trim().length > 42 ? '…' : '');
  }

  const ts = nowTimeStr();
  store.messagesByChat[activeId].push({
    id: `u_${Date.now()}`,
    role: 'user',
    content: query,
    created_at: ts
  });
  saveStore(store);

  await delay(SIMULATED_DELAY_MS);

  const curated = pickCuratedResponse(query, scope, lang);
  const botRecord = {
    id: `b_${Date.now()}`,
    chat_id: activeId,
    role: 'bot',
    content: curated.answer,
    answer: curated.answer,
    created_at: nowTimeStr(),
    isDemo: true,
    demoLabel: isTe ? 'డెమో ప్రివ్యూ · ప్రామాణిక నమూనా' : 'Demo Preview · Grounded Sample',
    ...curated
  };

  store.messagesByChat[activeId].push({
    id: botRecord.id,
    role: 'bot',
    content: curated.answer,
    created_at: botRecord.created_at,
    isDemo: true,
    demoLabel: botRecord.demoLabel,
    metadata: { ...curated }
  });
  saveStore(store);

  return botRecord;
}

