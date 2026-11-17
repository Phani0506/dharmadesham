/**
 * Mock & Reference Data for Dharmadesham Frontend Redesign
 *
 * IMPORTANT: All sample/mock structured responses, citations, and verification reports
 * carry explicit `isDemo: true` and `demoLabel: 'DEMO SAMPLE'` metadata so the UI
 * visibly identifies them as demonstrations and never misleads users into thinking
 * mock data is backend-validated.
 */

export const TODAYS_WISDOM = {
  id: 'wisdom_bg_2_50',
  sanskritTranslit: 'Yogah karmasu kausalam',
  sanskritDevanagari: 'योगः कर्मसु कौशलम्',
  translation: 'Excellence in action is Yoga.',
  reference: 'Bhagavad Gita 2.50',
  chapter: 2,
  verse: 50,
  scriptureId: 'GITA',
  fullSanskrit:
    'बुद्धियुक्तो जहातीह उभे सुकृतदुष्कृते ।\nतस्माद्योगाय युज्यस्व योगः कर्मसु कौशलम् ॥ २-५० ॥',
  fullTranslation:
    'Endowed with equanimity, one casts off in this life both good and evil deeds; therefore, devote yourself to Yoga. Excellence in action is Yoga.',
  context:
    'Lord Krishna explains to Arjuna that true skill in action lies not in external ambition, but in performing one’s duty with inner poise and detachment from egoistic outcomes.'
};

export const DAILY_VERSES_COLLECTION = [
  TODAYS_WISDOM,
  {
    id: 'wisdom_bg_2_47',
    sanskritTranslit: 'Karmanye vadhikaraste ma phaleshu kadachana',
    sanskritDevanagari: 'कर्मण्येवाधिकारस्ते मा फलेषु कदाचन',
    translation: 'You have a right to perform your prescribed duty, but you are not entitled to the fruits of action.',
    reference: 'Bhagavad Gita 2.47',
    scriptureId: 'GITA',
    context: 'The foundational verse of Nishkama Karma — acting wholeheartedly without anxiety over outcomes.'
  },
  {
    id: 'wisdom_bg_6_5',
    sanskritTranslit: 'Uddhared atmanatmanam natmanam avasadayet',
    sanskritDevanagari: 'उद्धरेदात्मनात्मानं नात्मानमवसादयेत्',
    translation: 'One must elevate, not degrade, oneself by one’s own mind. The mind alone is the friend of the conditioned soul, and its enemy as well.',
    reference: 'Bhagavad Gita 6.5',
    scriptureId: 'GITA',
    context: 'Krishna teaches self-mastery and mental resilience through disciplined awareness.'
  }
];

export const EXPLORE_TOPICS = [
  {
    id: 'dharma',
    name: 'Dharma',
    iconType: 'lotus',
    shortDesc: 'Righteous duty, cosmic order, and ethical living in daily choices.',
    verseCount: 42,
    sampleQuestion: 'How do I discern my Dharma when two duties conflict?'
  },
  {
    id: 'karma',
    name: 'Karma',
    iconType: 'infinity',
    shortDesc: 'Selfless action (Nishkama Karma), intention, and freedom from attachment.',
    verseCount: 38,
    sampleQuestion: 'What does the Bhagavad Gita teach about Nishkama Karma?'
  },
  {
    id: 'moksha',
    name: 'Moksha',
    iconType: 'meditation',
    shortDesc: 'Inner liberation, self-realization, and transcending sorrow.',
    verseCount: 29,
    sampleQuestion: 'What is the path to Moksha while living an active family life?'
  },
  {
    id: 'relationships',
    name: 'Relationships',
    iconType: 'people',
    shortDesc: 'Compassion, family duty, friendship, and navigating conflict with grace.',
    verseCount: 31,
    sampleQuestion: 'How do the Ramayana and Mahabharata guide family relationships?'
  }
];

export const DEMO_CHAT_MESSAGES = [
  {
    id: 'demo_user_1',
    role: 'user',
    content: "What does the Bhagavad Gita say about handling anxiety and stress in today's life?",
    timestamp: '9:41 AM',
    isDemo: true
  },
  {
    id: 'demo_bot_1',
    role: 'bot',
    timestamp: '9:41 AM',
    isDemo: true,
    demoLabel: 'DEMO SAMPLE — UI Reference Preview',
    content:
      'The Bhagavad Gita addresses anxiety through the concept of a steady mind ("Sthita Prajna") and selfless action ("Nishkama Karma").',
    structured: {
      summary:
        'The Bhagavad Gita addresses anxiety through the concept of a steady mind ("Sthita Prajna") and selfless action ("Nishkama Karma").',
      citation: {
        sanskrit:
          'योगस्थः कुरु कर्माणि सङ्गं त्यक्त्वा धनञ्जय ।\nसिद्ध्यसिद्ध्योः समो भूत्वा समत्वं योग उच्यते ॥',
        reference: 'Bhagavad Gita 2.48',
        translation:
          '“Perform your duty with a steady mind, without attachment to the results. Be the same in success and failure — this balance of mind is called Yoga.”',
        fullContext:
          'In Chapter 2 (Sankhya Yoga), Arjuna is overwhelmed by grief, trembling, and moral anxiety before the battle of Kurukshetra. Krishna counsels him that anxiety arises when the mind clings obsessively to future outcomes rather than resting in balanced awareness during present action.',
        relatedVerses: [
          {
            reference: 'Bhagavad Gita 2.47',
            sanskrit: 'कर्मण्येवाधिकारस्ते मा फलेषु कदाचन ।\nमा कर्मफलहेतुर्भूर्मा ते सङ्गोऽस्त्वकर्मणि ॥',
            translation: 'You have a right to perform your prescribed action, but never to the fruits of action.'
          },
          {
            reference: 'Bhagavad Gita 2.56',
            sanskrit: 'दुःखेष्वनुद्विग्नमनाः सुखेषु विगतस्पृहः ।\nवीतरागभयक्रोधः स्थितधीर्मुनिरुच्यते ॥',
            translation: 'One whose mind remains undisturbed amidst misery, who does not crave pleasure, and who is free from attachment, fear, and anger, is called a sage of steady wisdom.'
          },
          {
            reference: 'Bhagavad Gita 6.35',
            sanskrit: 'असंशयं महाबाहो मनो दुर्निग्रहं चलम् ।\nअभ्यासेन तु कौन्तेय वैराग्येण च गृह्यते ॥',
            translation: 'O mighty-armed son of Kunti, the mind is undoubtedly restless and difficult to curb, but it can be conquered through regular practice (Abhyasa) and detachment (Vairagya).'
          }
        ]
      },
      applicationTitle: 'How to apply this today:',
      applicationSteps: [
        'Focus on your actions, not overthinking the results.',
        'Maintain a daily practice (like meditation, pranayama or a few minutes of quiet reflection).',
        'See challenges as part of your growth, not as a personal failure.'
      ]
    }
  }
];

export const SUGGESTED_QUESTIONS = [
  "What does the Bhagavad Gita say about handling anxiety and stress in today's life?",
  'What does the Gita say about finding purpose?',
  'What is the difference between Dharma and Karma?',
  'Explain the meaning of Nishkama Karma.'
];

export const SCRIPTURES_CATALOG = [
  {
    id: 'GITA',
    title: 'Bhagavad Gita',
    subtitle: 'The dialogue on life, duty and liberation.',
    category: 'Smriti / Itihasa',
    chapters: '18 Chapters · 700 Verses',
    image: '/3.jpg',
    chatEnabled: true,
    overview:
      'Set on the battlefield of Kurukshetra, the Bhagavad Gita is a 700-verse philosophical dialogue between Prince Arjuna and Lord Krishna synthesizing Karma Yoga, Bhakti Yoga, and Jnana Yoga.',
    sampleVerses: [
      {
        reference: 'Bhagavad Gita 2.47',
        sanskrit: 'कर्मण्येवाधिकारस्ते मा फलेषु कदाचन ।\nमा कर्मफलहेतुर्भूर्मा ते सङ्गोऽस्त्वकर्मणि ॥',
        translation: 'You have a right to perform your prescribed duties, but you are not entitled to the fruits of your actions.'
      },
      {
        reference: 'Bhagavad Gita 2.48',
        sanskrit: 'योगस्थः कुरु कर्माणि सङ्गं त्यक्त्वा धनञ्जय ।\nसिद्ध्यसिद्ध्योः समो भूत्वा समत्वं योग उच्यते ॥',
        translation: 'Perform your duty with a steady mind, without attachment to the results. Be the same in success and failure — this balance of mind is called Yoga.'
      }
    ]
  },
  {
    id: 'MAHABHARATA',
    title: 'Mahabharata',
    subtitle: 'The great epic of dharma, human nature and righteous living.',
    category: 'Itihasa',
    chapters: '18 Parvas · ~100,000 Shlokas',
    image: '/2.jpg',
    chatEnabled: true,
    overview:
      'Composed by Maharishi Vyasa, the Mahabharata explores the subtleties of Dharma (Dharma-sukshma) through the dynastic struggle of the Pandavas and Kauravas, statecraft in the Shanti Parva, and moral resilience.',
    sampleVerses: [
      {
        reference: 'Mahabharata, Karna Parva 69.59',
        sanskrit: 'धारणाद्धर्ममित्याहुर्धर्मो धारयते प्रजाः ।\nयत्स्याद्धारणसंयुक्तं स धर्म इति निश्चयः ॥',
        translation: 'Dharma is so called because it upholds and sustains; Dharma sustains all creatures. That which upholds and nourishes is truly Dharma.'
      }
    ]
  },
  {
    id: 'RAMAYANA',
    title: 'Ramayana',
    subtitle: 'The story of dharma, ideal conduct and divine leadership.',
    category: 'Itihasa (Adi Kavya)',
    chapters: '7 Kandas · 24,000 Verses',
    image: '/1.jpg',
    chatEnabled: true,
    overview:
      'Composed by Maharishi Valmiki, the Ramayana chronicles the life of Sri Rama, Sita, Lakshmana, and Hanuman—illuminating truthfulness, steadfastness to one’s word, devotion, and compassionate governance.',
    sampleVerses: [
      {
        reference: 'Valmiki Ramayana, Ayodhya Kanda 109.11',
        sanskrit: 'सत्यमेवेश्वरो लोके सत्ये धर्मः सदाश्रितः ।\nसत्यमूलानि सर्वाणि सत्यान्नास्ति परं पदम् ॥',
        translation: 'Truth alone is the highest principle in the world; upon Truth does Dharma ever rest. All virtues have Truth as their root; there is no state higher than Truth.'
      }
    ]
  },
  {
    id: 'YAJUR_VEDA',
    title: 'Yajur Veda',
    subtitle: 'Mantras, rituals and the science of righteous living.',
    category: 'Shruti / Veda',
    chapters: '40 Adhyayas (Shukla) & Krishna Shakhas',
    image: '/assets/knowledge-scriptures.jpg',
    chatEnabled: false,
    overview:
      'One of the four primary Vedas, containing liturgical mantras and major Upanishads including the Isha Upanishad, Brihadaranyaka Upanishad, Katha Upanishad, and Taittiriya Upanishad.',
    sampleVerses: [
      {
        reference: 'Yajur Veda (Isha Upanishad 1)',
        sanskrit: 'ईशावास्यमिदं सर्वं यत्किञ्च जगत्यां जगत् ।\nतेन त्यक्तेन भुञ्जीथा मा गृधः कस्यस्विद्धनम् ॥',
        translation: 'All this that moves in the universe is enveloped by the Divine. Enjoy through renunciation; do not covet anyone’s wealth.'
      }
    ]
  },
  {
    id: 'MANUSMRITI',
    title: 'Manusmriti',
    subtitle: 'Ancient discourse on social order, ethics and duty.',
    category: 'Dharmashastra',
    chapters: '12 Chapters',
    image: '/bg.jpg',
    chatEnabled: false,
    overview:
      'An ancient Dharmashastra text discussing personal discipline, ten universal characteristics of Dharma (Dashakam Dharma Lakshanam), and historical legal-social norms.',
    sampleVerses: [
      {
        reference: 'Manusmriti 6.92',
        sanskrit: 'धृतिः क्षमा दमोऽस्तेयं शौचमिन्द्रियनिग्रहः ।\nधीर्विद्या सत्यमक्रोधो दशकं धर्मलक्षणम् ॥',
        translation: 'Fortitude, forgiveness, self-control, non-stealing, purity, mastery of the senses, wisdom, learning, truthfulness, and absence of anger — these ten are the marks of Dharma.'
      }
    ]
  }
];

export const KNOWLEDGE_TILES = [
  {
    id: 'concepts',
    title: 'Key Concepts',
    subtitle: 'Dharma, Karma, Moksha and more',
    icon: 'lotus',
    items: [
      {
        term: 'Sthita Prajna (स्थितप्रज्ञ)',
        source: 'Bhagavad Gita 2.54–72',
        summary: 'One of steady wisdom whose mind remains unshaken in adversity and free from craving in pleasure.'
      },
      {
        term: 'Nishkama Karma (निष्काम कर्म)',
        source: 'Bhagavad Gita 2.47, 3.19',
        summary: 'Performing one’s duty with excellence and dedication without selfish attachment to the reward.'
      },
      {
        term: 'Svadharma (स्वधर्म)',
        source: 'Bhagavad Gita 3.35, 18.47',
        summary: 'One’s authentic duty aligned with one’s nature (Svabhava) and stage of life.'
      },
      {
        term: 'Atman & Brahman (आत्मन् / ब्रह्मन्)',
        source: 'Upanishads & Gita Chap. 2, 13',
        summary: 'The eternal,witnessing consciousness within each being and its unity with the ultimate reality.'
      }
    ]
  },
  {
    id: 'topics',
    title: 'Topics',
    subtitle: 'Relationships, lifestyle, leadership, etc.',
    icon: 'layers',
    items: [
      {
        term: 'Mental Peace & Anxiety',
        source: 'Bhagavad Gita Ch. 2 & 6',
        summary: 'Practical contemplation on equanimity (Samatvam), breath regulation, and mastering a restless mind.'
      },
      {
        term: 'Dharmic Leadership',
        source: 'Ramayana (Ayodhya Kanda) & Gita 3.21',
        summary: 'Leading by personal example (Yad yad acharati shreshthah) and servant-stewardship.'
      },
      {
        term: 'Navigating Moral Dilemmas',
        source: 'Mahabharata (Udyoga & Shanti Parva)',
        summary: 'Weighing truth, non-harm (Ahimsa), and responsibility when choices are grey.'
      },
      {
        term: 'Family & Duty',
        source: 'Valmiki Ramayana & Vidura Niti',
        summary: 'Balancing affection with integrity, mutual respect, and truthful communication.'
      }
    ]
  },
  {
    id: 'guides',
    title: 'Guides',
    subtitle: 'Practical wisdom for daily life',
    icon: 'compass',
    items: [
      {
        term: '5-Minute Morning Sankalpa',
        source: 'Daily Practice Guide',
        summary: 'Begin the day by dedicating your work to a higher purpose before checking messages.'
      },
      {
        term: 'Pause Before Reacting (Kshama & Dama)',
        source: 'Bhagavad Gita 16.1–3',
        summary: 'Using a 3-breath pause in heated moments to respond from clarity rather than impulse.'
      },
      {
        term: 'Reading the Gita for Beginners',
        source: 'Study Roadmap',
        summary: 'Start with Chapter 2 (verses 47–72), Chapter 12 (Bhakti), and Chapter 18 (Summary).'
      }
    ]
  },
  {
    id: 'glossary',
    title: 'Glossary',
    subtitle: 'Important terms and their meanings',
    icon: 'type',
    items: [
      {
        term: 'Abhyasa (अभ्यास)',
        source: 'Bhagavad Gita 6.35',
        summary: 'Consistent, patient practice to bring the wandering mind back to stillness.'
      },
      {
        term: 'Vairagya (वैराग्य)',
        source: 'Bhagavad Gita 6.35',
        summary: 'Dispassion or non-attachment toward fleeting sensory outcomes.'
      },
      {
        term: 'Sattva, Rajas, Tamas (त्रिगुण)',
        source: 'Bhagavad Gita Ch. 14',
        summary: 'The three modes of material nature: harmony/clarity (Sattva), passion/restlessness (Rajas), and inertia/ignorance (Tamas).'
      },
      {
        term: 'Shruti & Smriti (श्रुति / स्मृति)',
        source: 'Canonical Classification',
        summary: 'Shruti refers to revealed Vedic corpus (Vedas & Upanishads); Smriti refers to remembered texts (Itihasas, Puranas, Dharmashastras).'
      }
    ]
  }
];

export const DEMO_VERIFICATION_SAMPLES = [
  {
    id: 'sample_claim_1',
    isDemo: true,
    demoLabel: 'DEMO SAMPLE — Prototype Preview Only (Not Backend-Validated)',
    claimInput: '“The Bhagavad Gita says you should stop working and leave everything to fate.”',
    mode: 'Write Claim',
    verdict: 'Misrepresented',
    verdictTone: 'warning',
    claimAnalysis:
      'The claim asserts that the Bhagavad Gita advocates passivity or abandoning action in favor of fatalism.',
    scripturalEvidence: {
      reference: 'Bhagavad Gita 2.47 & 3.8',
      sanskrit: 'मा कर्मफलहेतुर्भूर्मा ते सङ्गोऽस्त्वकर्मणि ॥ (2.47)\nनियतं कुरु कर्म त्वं कर्म ज्यायो ह्यकर्मणः ॥ (3.8)',
      translation:
        '“Never let yourattachment be to inaction (ma te sango’stv akarmani).” (2.47) / “Perform your prescribed duty, for action is superior to inaction.” (3.8)'
    },
    contextAndInterpretation:
      'Krishna explicitly rejects inaction in the second half of Gita 2.47 and throughout Chapter 3. Detachment from results means freeing the mind from anxiety over outcomes while acting with full effort and skill.'
  },
  {
    id: 'sample_claim_2',
    isDemo: true,
    demoLabel: 'DEMO SAMPLE — Prototype Preview Only (Not Backend-Validated)',
    claimInput: 'https://www.instagram.com/reel/dharma-anxiety-gita-248',
    mode: 'Link',
    verdict: 'Supported',
    verdictTone: 'supported',
    claimAnalysis:
      'The reel states that Bhagavad Gita 2.48 defines Yoga as mental equanimity (Samatvam) in both success and failure.',
    scripturalEvidence: {
      reference: 'Bhagavad Gita 2.48',
      sanskrit: 'सिद्ध्यसिद्ध्योः समो भूत्वा समत्वं योग उच्यते ॥',
      translation: '“Remaining equal in success and failure — such equanimity of mind is called Yoga.”'
    },
    contextAndInterpretation:
      'Directly matches the second pada of Chapter 2, Verse 48 (samatvam yoga ucyate).'
  }
];

export const INITIAL_SAVED_ITEMS = [
  {
    id: 'saved_bg_2_48',
    type: 'verse',
    isDemo: true,
    demoLabel: 'Sample Bookmark',
    reference: 'Bhagavad Gita 2.48',
    sanskrit:
      'योगस्थः कुरु कर्माणि सङ्गं त्यक्त्वा धनञ्जय ।\nसिद्ध्यसिद्ध्योः समो भूत्वा समत्वं योग उच्यते ॥',
    translation:
      'Perform your duty with a steady mind, without attachment to the results. Be the same in success and failure — this balance of mind is called Yoga.',
    note: 'Handling anxiety and stress through Sthita Prajna & Nishkama Karma.',
    savedAt: 'Today'
  },
  {
    id: 'saved_bg_2_50',
    type: 'verse',
    isDemo: true,
    demoLabel: 'Sample Bookmark',
    reference: 'Bhagavad Gita 2.50',
    sanskrit: 'Yogah karmasu kausalam (योगः कर्मसु कौशलम्)',
    translation: 'Excellence in action is Yoga.',
    note: 'Today’s Wisdom verse from Home screen.',
    savedAt: 'Today'
  }
];
