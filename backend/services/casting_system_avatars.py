"""
FlixSyncTV — Casting System Avatars (Extended)
===============================================

Teen Actors (101-125), Teen Actresses (126-150),
Child Actors (151-170), Child Actresses (171-190),
Young Child Actors (191-205), Young Child Actresses (206-220)
"""

from services.casting_system_core import (
    Avatar, AvatarCategory, Archetype, PerformanceType,
    BudgetTier, Ethnicity, get_avatar_database
)


def extend_avatar_database():
    """Extend the avatar database with remaining categories"""
    db = get_avatar_database()
    
    # =========================================================================
    # TEEN ACTORS (101-125)
    # =========================================================================
    
    teen_actors = [
        ("TEENACT101", "Aiden Hart", Ethnicity.WHITE, "5'9\"", "Charismatic and adventurous, loves skateboarding and music.", ["charismatic", "adventurous", "energetic"], Archetype.REBEL),
        ("TEENACT102", "Marcus Reed", Ethnicity.BLACK, "5'10\"", "Confident and bold, with strong leadership instincts.", ["confident", "bold", "leader"], Archetype.HERO),
        ("TEENACT103", "Leo Bennett", Ethnicity.WHITE, "5'8\"", "Quiet and introspective, passionate about reading and chess.", ["introspective", "intelligent", "thoughtful"], Archetype.INTELLECTUAL),
        ("TEENACT104", "Jamal Carter", Ethnicity.BLACK, "5'9\"", "Friendly and outgoing, love for music and social life.", ["friendly", "outgoing", "musical"], Archetype.COMIC_RELIEF),
        ("TEENACT105", "Ethan Cole", Ethnicity.WHITE, "5'9\"", "Creative and artistic, focused on painting and theater.", ["creative", "artistic", "expressive"], Archetype.ARTIST),
        ("TEENACT106", "Diego Navarro", Ethnicity.LATINO, "5'10\"", "Energetic and daring, passion for soccer and outdoor adventure.", ["energetic", "daring", "athletic"], Archetype.EXPLORER),
        ("TEENACT107", "Noah Kim", Ethnicity.EAST_ASIAN, "5'8\"", "Intelligent and disciplined, strong interest in science and robotics.", ["intelligent", "disciplined", "inventive"], Archetype.INTELLECTUAL),
        ("TEENACT108", "Lucas Moreno", Ethnicity.LATINO, "5'9\"", "Charming and witty, drawn to performing arts.", ["charming", "witty", "theatrical"], Archetype.TRICKSTER),
        ("TEENACT109", "Tyler Brooks", Ethnicity.WHITE, "5'9\"", "Laid-back and humorous, passion for skateboarding and video creation.", ["laid-back", "humorous", "creative"], Archetype.COMIC_RELIEF),
        ("TEENACT110", "Malik Johnson", Ethnicity.BLACK, "5'10\"", "Strong-willed and athletic, focus on basketball and mentorship.", ["athletic", "strong-willed", "leader"], Archetype.LEADER),
        ("TEENACT111", "Ryan O'Connor", Ethnicity.WHITE, "5'9\"", "Friendly and creative, love for writing and music.", ["friendly", "creative", "imaginative"], Archetype.ARTIST),
        ("TEENACT112", "Jayden Lewis", Ethnicity.BLACK, "5'9\"", "Charismatic and social, strong theater experience.", ["charismatic", "social", "theatrical"], Archetype.EVERYMAN),
        ("TEENACT113", "Aaron Patel", Ethnicity.SOUTH_ASIAN, "5'8\"", "Quiet and analytical, passion for math and puzzles.", ["analytical", "quiet", "intelligent"], Archetype.SAGE),
        ("TEENACT114", "Caleb Wright", Ethnicity.WHITE, "5'10\"", "Adventurous and bold, love for hiking and sports.", ["adventurous", "bold", "athletic"], Archetype.HERO),
        ("TEENACT115", "Zion Walker", Ethnicity.BLACK, "5'10\"", "Confident and driven, with leadership and athletic ability.", ["confident", "driven", "leader"], Archetype.LEADER),
        ("TEENACT116", "Ben Fischer", Ethnicity.WHITE, "5'8\"", "Creative and quirky, passionate about music and photography.", ["creative", "quirky", "artistic"], Archetype.ARTIST),
        ("TEENACT117", "Andre Dupont", Ethnicity.BLACK, "5'10\"", "Energetic and outgoing, thrives in social environments.", ["energetic", "outgoing", "social"], Archetype.EVERYMAN),
        ("TEENACT118", "Miguel Santos", Ethnicity.LATINO, "5'9\"", "Warm and friendly, love for storytelling and performance.", ["warm", "friendly", "storyteller"], Archetype.CAREGIVER),
        ("TEENACT119", "Theo Larsen", Ethnicity.WHITE, "5'9\"", "Disciplined and focused, passion for academics and chess.", ["disciplined", "focused", "serious"], Archetype.INTELLECTUAL),
        ("TEENACT120", "Jordan Miles", Ethnicity.BLACK, "5'9\"", "Playful and charismatic, love for music and community.", ["playful", "charismatic", "musical"], Archetype.TRICKSTER),
        ("TEENACT121", "Owen Price", Ethnicity.WHITE, "5'8\"", "Quiet and artistic, enjoys painting and reading.", ["quiet", "artistic", "introspective"], Archetype.ARTIST),
        ("TEENACT122", "Kaito Mori", Ethnicity.EAST_ASIAN, "5'9\"", "Disciplined and skilled in martial arts.", ["disciplined", "skilled", "focused"], Archetype.WARRIOR),
        ("TEENACT123", "Samir Rahman", Ethnicity.SOUTH_ASIAN, "5'9\"", "Friendly and humorous, strong improv skills.", ["friendly", "humorous", "improvisational"], Archetype.COMIC_RELIEF),
        ("TEENACT124", "Eli Thompson", Ethnicity.WHITE, "5'10\"", "Adventurous and brave, loves exploration and sports.", ["adventurous", "brave", "athletic"], Archetype.HERO),
        ("TEENACT125", "Dante Russo", Ethnicity.WHITE, "5'10\"", "Stylish and confident, love for music and social life.", ["stylish", "confident", "charismatic"], Archetype.REBEL),
    ]
    
    for data in teen_actors:
        avatar = Avatar(
            id=data[0], name=data[1], category=AvatarCategory.TEEN_ACTOR,
            ethnicity=data[2], height=data[3], backstory=data[4],
            traits=data[5], primary_archetype=data[6],
            secondary_archetypes=[], performance_types=[PerformanceType.DRAMATIC, PerformanceType.COMEDIC],
            budget_fit=[BudgetTier.LOWER, BudgetTier.MID, BudgetTier.HIGH, BudgetTier.ULTRA]
        )
        db[avatar.id] = avatar
    
    # =========================================================================
    # TEEN ACTRESSES (126-150)
    # =========================================================================
    
    teen_actresses = [
        ("TEENACTRESS126", "Lily Hart", Ethnicity.WHITE, "5'5\"", "Friendly and curious, love for nature and photography.", ["friendly", "curious", "adventurous"], Archetype.EXPLORER),
        ("TEENACTRESS127", "Ava Brooks", Ethnicity.WHITE, "5'4\"", "Outgoing and witty, strong comedic timing.", ["outgoing", "witty", "comedic"], Archetype.COMIC_RELIEF),
        ("TEENACTRESS128", "Sofia Martinez", Ethnicity.LATINO, "5'5\"", "Artistic and thoughtful, passionate about storytelling.", ["artistic", "thoughtful", "creative"], Archetype.ARTIST),
        ("TEENACTRESS129", "Maya Johnson", Ethnicity.BLACK, "5'6\"", "Strong-willed and athletic, with leadership qualities.", ["strong-willed", "athletic", "leader"], Archetype.LEADER),
        ("TEENACTRESS130", "Emma Reed", Ethnicity.WHITE, "5'5\"", "Intelligent and poised, love for debate and literature.", ["intelligent", "poised", "articulate"], Archetype.INTELLECTUAL),
        ("TEENACTRESS131", "Nina Park", Ethnicity.EAST_ASIAN, "5'5\"", "Creative and disciplined, passion for music.", ["creative", "disciplined", "musical"], Archetype.ARTIST),
        ("TEENACTRESS132", "Isabella Cruz", Ethnicity.LATINO, "5'5\"", "Charming and lively, love for dance and social life.", ["charming", "lively", "social"], Archetype.LOVE_INTEREST),
        ("TEENACTRESS133", "Jade Wilson", Ethnicity.BLACK, "5'6\"", "Independent and witty, thrives in bold roles.", ["independent", "witty", "bold"], Archetype.REBEL),
        ("TEENACTRESS134", "Priya Nair", Ethnicity.SOUTH_ASIAN, "5'4\"", "Intelligent and disciplined, focused on academics.", ["intelligent", "disciplined", "focused"], Archetype.SAGE),
        ("TEENACTRESS135", "Hannah Moore", Ethnicity.WHITE, "5'5\"", "Friendly and grounded, involved in community.", ["friendly", "grounded", "supportive"], Archetype.CAREGIVER),
        ("TEENACTRESS136", "Zoe Bennett", Ethnicity.WHITE, "5'5\"", "Creative and expressive, thrives in theatrical roles.", ["creative", "expressive", "theatrical"], Archetype.ARTIST),
        ("TEENACTRESS137", "Aaliyah King", Ethnicity.BLACK, "5'6\"", "Charismatic and confident, natural leadership.", ["charismatic", "confident", "leader"], Archetype.LEADER),
        ("TEENACTRESS138", "Camila Torres", Ethnicity.LATINO, "5'5\"", "Energetic and adventurous, loves dance and sports.", ["energetic", "adventurous", "athletic"], Archetype.EXPLORER),
        ("TEENACTRESS139", "Rina Sato", Ethnicity.EAST_ASIAN, "5'4\"", "Focused and disciplined, martial arts training.", ["focused", "disciplined", "skilled"], Archetype.WARRIOR),
        ("TEENACTRESS140", "Madison Clark", Ethnicity.WHITE, "5'5\"", "Determined and creative, passionate about writing.", ["determined", "creative", "passionate"], Archetype.ARTIST),
        ("TEENACTRESS141", "Layla Hassan", Ethnicity.MIDDLE_EASTERN, "5'5\"", "Curious and artistic, love for music and expression.", ["curious", "artistic", "expressive"], Archetype.ARTIST),
        ("TEENACTRESS142", "Talia Green", Ethnicity.BLACK, "5'6\"", "Playful and outgoing, thrives in comedic roles.", ["playful", "outgoing", "comedic"], Archetype.COMIC_RELIEF),
        ("TEENACTRESS143", "Naomi Lewis", Ethnicity.BLACK, "5'6\"", "Confident and charismatic, ideal for heroic roles.", ["confident", "charismatic", "bold"], Archetype.HERO),
        ("TEENACTRESS144", "Elena Petrova", Ethnicity.WHITE, "5'6\"", "Elegant and intelligent, perfect for refined roles.", ["elegant", "intelligent", "refined"], Archetype.SAGE),
        ("TEENACTRESS145", "Aria Collins", Ethnicity.WHITE, "5'5\"", "Empathetic and nurturing, thrives in supportive roles.", ["empathetic", "nurturing", "kind"], Archetype.CAREGIVER),
        ("TEENACTRESS146", "Mei Chen", Ethnicity.EAST_ASIAN, "5'4\"", "Artistic and disciplined, passion for dance.", ["artistic", "disciplined", "graceful"], Archetype.ARTIST),
        ("TEENACTRESS147", "Valentina Rios", Ethnicity.LATINO, "5'6\"", "Adventurous and bold, ideal for action roles.", ["adventurous", "bold", "athletic"], Archetype.WARRIOR),
        ("TEENACTRESS148", "Brooklyn Adams", Ethnicity.WHITE, "5'5\"", "Friendly and curious, enjoys nature and storytelling.", ["friendly", "curious", "imaginative"], Archetype.INNOCENT),
        ("TEENACTRESS149", "Amira Khan", Ethnicity.SOUTH_ASIAN, "5'5\"", "Intelligent and determined, thrives in thoughtful roles.", ["intelligent", "determined", "focused"], Archetype.INTELLECTUAL),
        ("TEENACTRESS150", "Skye Robinson", Ethnicity.WHITE, "5'5\"", "Energetic and playful, perfect for lively characters.", ["energetic", "playful", "cheerful"], Archetype.COMIC_RELIEF),
    ]
    
    for data in teen_actresses:
        avatar = Avatar(
            id=data[0], name=data[1], category=AvatarCategory.TEEN_ACTRESS,
            ethnicity=data[2], height=data[3], backstory=data[4],
            traits=data[5], primary_archetype=data[6],
            secondary_archetypes=[], performance_types=[PerformanceType.DRAMATIC, PerformanceType.COMEDIC],
            budget_fit=[BudgetTier.LOWER, BudgetTier.MID, BudgetTier.HIGH, BudgetTier.ULTRA]
        )
        db[avatar.id] = avatar
    
    # =========================================================================
    # CHILD ACTORS (151-170)
    # =========================================================================
    
    child_actors = [
        ("CHILD151", "Oliver Grant", Ethnicity.WHITE, "4'6\"", "Curious and imaginative, loves drawing and outdoor adventures.", ["curious", "imaginative", "adventurous"], Archetype.INNOCENT),
        ("CHILD152", "Malik Turner", Ethnicity.BLACK, "4'7\"", "Friendly and playful, enjoys soccer and storytelling.", ["friendly", "playful", "energetic"], Archetype.SIDEKICK),
        ("CHILD153", "Ethan Brooks", Ethnicity.WHITE, "4'6\"", "Quiet and thoughtful, loves reading and puzzles.", ["quiet", "thoughtful", "intelligent"], Archetype.SAGE),
        ("CHILD154", "Noah Kim", Ethnicity.EAST_ASIAN, "4'7\"", "Intelligent and curious, enjoys robotics and science.", ["intelligent", "curious", "inventive"], Archetype.INTELLECTUAL),
        ("CHILD155", "Lucas Martinez", Ethnicity.LATINO, "4'8\"", "Energetic and outgoing, loves sports and exploration.", ["energetic", "outgoing", "adventurous"], Archetype.EXPLORER),
        ("CHILD156", "Jayden Williams", Ethnicity.BLACK, "4'7\"", "Creative and musical, enjoys theater and dance.", ["creative", "musical", "expressive"], Archetype.ARTIST),
        ("CHILD157", "Leo Thompson", Ethnicity.WHITE, "4'6\"", "Kind-hearted and empathetic, loves animals.", ["kind", "empathetic", "gentle"], Archetype.CAREGIVER),
        ("CHILD158", "Andre Lewis", Ethnicity.BLACK, "4'8\"", "Confident and playful, enjoys games and competition.", ["confident", "playful", "competitive"], Archetype.HERO),
        ("CHILD159", "Ben Carter", Ethnicity.WHITE, "4'6\"", "Quiet and imaginative, loves building and drawing.", ["quiet", "imaginative", "creative"], Archetype.ARTIST),
        ("CHILD160", "Mateo Rivera", Ethnicity.LATINO, "4'7\"", "Friendly and daring, enjoys storytelling and adventure.", ["friendly", "daring", "storyteller"], Archetype.EXPLORER),
        ("CHILD161", "Ryan O'Neill", Ethnicity.WHITE, "4'7\"", "Creative and curious, enjoys music and theater.", ["creative", "curious", "theatrical"], Archetype.ARTIST),
        ("CHILD162", "Caleb Wright", Ethnicity.WHITE, "4'8\"", "Disciplined and active, enjoys hiking and sports.", ["disciplined", "active", "athletic"], Archetype.HERO),
        ("CHILD163", "Samir Haddad", Ethnicity.MIDDLE_EASTERN, "4'7\"", "Friendly and humorous, enjoys games and improv.", ["friendly", "humorous", "playful"], Archetype.COMIC_RELIEF),
        ("CHILD164", "Dylan Parker", Ethnicity.WHITE, "4'6\"", "Shy but clever, loves reading and puzzles.", ["shy", "clever", "thoughtful"], Archetype.SAGE),
        ("CHILD165", "Kaito Mori", Ethnicity.EAST_ASIAN, "4'7\"", "Focused and disciplined, enjoys martial arts.", ["focused", "disciplined", "skilled"], Archetype.WARRIOR),
        ("CHILD166", "Zion Brooks", Ethnicity.BLACK, "4'8\"", "Outgoing and energetic, enjoys sports and storytelling.", ["outgoing", "energetic", "bold"], Archetype.HERO),
        ("CHILD167", "Theo Larsen", Ethnicity.WHITE, "4'6\"", "Quiet and serious, loves chess and reading.", ["quiet", "serious", "intelligent"], Archetype.INTELLECTUAL),
        ("CHILD168", "Marcus Hill", Ethnicity.BLACK, "4'7\"", "Friendly and playful, enjoys music and teamwork.", ["friendly", "playful", "musical"], Archetype.SIDEKICK),
        ("CHILD169", "Elijah Stone", Ethnicity.MIXED, "4'7\"", "Kind and creative, loves painting and storytelling.", ["kind", "creative", "emotional"], Archetype.ARTIST),
        ("CHILD170", "Pablo Cruz", Ethnicity.LATINO, "4'8\"", "Adventurous and daring, loves outdoor challenges.", ["adventurous", "daring", "athletic"], Archetype.EXPLORER),
    ]
    
    for data in child_actors:
        avatar = Avatar(
            id=data[0], name=data[1], category=AvatarCategory.CHILD_ACTOR,
            ethnicity=data[2], height=data[3], backstory=data[4],
            traits=data[5], primary_archetype=data[6],
            secondary_archetypes=[], performance_types=[PerformanceType.DRAMATIC, PerformanceType.FANTASY],
            budget_fit=[BudgetTier.LOWER, BudgetTier.MID, BudgetTier.HIGH, BudgetTier.ULTRA]
        )
        db[avatar.id] = avatar
    
    # =========================================================================
    # CHILD ACTRESSES (171-190)
    # =========================================================================
    
    child_actresses = [
        ("CHILDACTRESS171", "Lily Anderson", Ethnicity.WHITE, "4'6\"", "Curious and playful, loves nature and art.", ["curious", "playful", "artistic"], Archetype.INNOCENT),
        ("CHILDACTRESS172", "Ava Johnson", Ethnicity.BLACK, "4'7\"", "Friendly and outgoing, enjoys dance and music.", ["friendly", "outgoing", "musical"], Archetype.ARTIST),
        ("CHILDACTRESS173", "Maya Patel", Ethnicity.SOUTH_ASIAN, "4'6\"", "Intelligent and curious, loves reading and science.", ["intelligent", "curious", "studious"], Archetype.INTELLECTUAL),
        ("CHILDACTRESS174", "Sofia Ramirez", Ethnicity.LATINO, "4'7\"", "Creative and energetic, enjoys painting and theater.", ["creative", "energetic", "theatrical"], Archetype.ARTIST),
        ("CHILDACTRESS175", "Naomi Lewis", Ethnicity.BLACK, "4'8\"", "Confident and playful, enjoys sports and leadership.", ["confident", "playful", "athletic"], Archetype.LEADER),
        ("CHILDACTRESS176", "Emma Collins", Ethnicity.WHITE, "4'6\"", "Quiet and artistic, loves drawing and storytelling.", ["quiet", "artistic", "imaginative"], Archetype.ARTIST),
        ("CHILDACTRESS177", "Zara Khan", Ethnicity.MIDDLE_EASTERN, "4'7\"", "Friendly and adventurous, enjoys exploring.", ["friendly", "adventurous", "curious"], Archetype.EXPLORER),
        ("CHILDACTRESS178", "Chloe Bennett", Ethnicity.WHITE, "4'6\"", "Shy but clever, enjoys puzzles and reading.", ["shy", "clever", "thoughtful"], Archetype.SAGE),
        ("CHILDACTRESS179", "Aaliyah Moore", Ethnicity.BLACK, "4'7\"", "Energetic and playful, loves music and dance.", ["energetic", "playful", "musical"], Archetype.COMIC_RELIEF),
        ("CHILDACTRESS180", "Isabella Torres", Ethnicity.LATINO, "4'7\"", "Disciplined and intelligent, enjoys academics.", ["disciplined", "intelligent", "focused"], Archetype.INTELLECTUAL),
        ("CHILDACTRESS181", "Rina Sato", Ethnicity.EAST_ASIAN, "4'6\"", "Quiet and focused, loves reading and strategy.", ["quiet", "focused", "intelligent"], Archetype.SAGE),
        ("CHILDACTRESS182", "Grace Miller", Ethnicity.WHITE, "4'6\"", "Friendly and creative, enjoys arts and crafts.", ["friendly", "creative", "artistic"], Archetype.ARTIST),
        ("CHILDACTRESS183", "Layla Hassan", Ethnicity.MIDDLE_EASTERN, "4'7\"", "Adventurous and outgoing, enjoys sports.", ["adventurous", "outgoing", "athletic"], Archetype.EXPLORER),
        ("CHILDACTRESS184", "Brooklyn Adams", Ethnicity.WHITE, "4'7\"", "Kind and empathetic, loves animals.", ["kind", "empathetic", "gentle"], Archetype.CAREGIVER),
        ("CHILDACTRESS185", "Valentina Rios", Ethnicity.LATINO, "4'8\"", "Energetic and daring, enjoys outdoor adventures.", ["energetic", "daring", "adventurous"], Archetype.EXPLORER),
        ("CHILDACTRESS186", "Mei Chen", Ethnicity.EAST_ASIAN, "4'6\"", "Creative and disciplined, loves music and painting.", ["creative", "disciplined", "artistic"], Archetype.ARTIST),
        ("CHILDACTRESS187", "Hannah Scott", Ethnicity.WHITE, "4'7\"", "Friendly and outgoing, enjoys sports and events.", ["friendly", "outgoing", "athletic"], Archetype.EVERYMAN),
        ("CHILDACTRESS188", "Amara King", Ethnicity.BLACK, "4'7\"", "Playful and energetic, enjoys dance and storytelling.", ["playful", "energetic", "expressive"], Archetype.COMIC_RELIEF),
        ("CHILDACTRESS189", "Elena Petrova", Ethnicity.WHITE, "4'6\"", "Elegant and thoughtful, enjoys reading and classical arts.", ["elegant", "thoughtful", "refined"], Archetype.SAGE),
        ("CHILDACTRESS190", "Skye Robinson", Ethnicity.MIXED, "4'7\"", "Friendly and playful, loves music and games.", ["friendly", "playful", "cheerful"], Archetype.INNOCENT),
    ]
    
    for data in child_actresses:
        avatar = Avatar(
            id=data[0], name=data[1], category=AvatarCategory.CHILD_ACTRESS,
            ethnicity=data[2], height=data[3], backstory=data[4],
            traits=data[5], primary_archetype=data[6],
            secondary_archetypes=[], performance_types=[PerformanceType.DRAMATIC, PerformanceType.FANTASY],
            budget_fit=[BudgetTier.LOWER, BudgetTier.MID, BudgetTier.HIGH, BudgetTier.ULTRA]
        )
        db[avatar.id] = avatar
    
    # =========================================================================
    # YOUNG CHILD ACTORS (191-205)
    # =========================================================================
    
    young_child_actors = [
        ("YCHILD191", "Owen Parker", Ethnicity.WHITE, "3'8\"", "Curious and playful, loves exploring and building.", ["curious", "playful", "imaginative"], Archetype.INNOCENT),
        ("YCHILD192", "Malik Johnson", Ethnicity.BLACK, "3'9\"", "Energetic and cheerful, enjoys games and movement.", ["energetic", "cheerful", "playful"], Archetype.INNOCENT),
        ("YCHILD193", "Theo Miller", Ethnicity.WHITE, "3'7\"", "Shy and clever, loves puzzles and quiet play.", ["shy", "clever", "thoughtful"], Archetype.INNOCENT),
        ("YCHILD194", "Lucas Nguyen", Ethnicity.EAST_ASIAN, "3'8\"", "Curious and inventive, enjoys experimenting.", ["curious", "inventive", "creative"], Archetype.INNOCENT),
        ("YCHILD195", "Jasper Reed", Ethnicity.WHITE, "3'9\"", "Adventurous and bold, loves storytelling.", ["adventurous", "bold", "imaginative"], Archetype.INNOCENT),
        ("YCHILD196", "Noah Patel", Ethnicity.SOUTH_ASIAN, "3'7\"", "Quiet and intelligent, enjoys books and learning.", ["quiet", "intelligent", "studious"], Archetype.INNOCENT),
        ("YCHILD197", "Eli Thompson", Ethnicity.WHITE, "3'8\"", "Playful and social, loves music and games.", ["playful", "social", "musical"], Archetype.INNOCENT),
        ("YCHILD198", "Mateo Cruz", Ethnicity.LATINO, "3'9\"", "Friendly and outgoing, enjoys adventure.", ["friendly", "outgoing", "adventurous"], Archetype.INNOCENT),
        ("YCHILD199", "Caleb Wright", Ethnicity.WHITE, "3'8\"", "Creative and curious, loves building and drawing.", ["creative", "curious", "artistic"], Archetype.INNOCENT),
        ("YCHILD200", "Zion Brooks", Ethnicity.BLACK, "3'9\"", "Energetic and daring, enjoys challenges.", ["energetic", "daring", "bold"], Archetype.INNOCENT),
        ("YCHILD201", "Arthur Collins", Ethnicity.WHITE, "3'8\"", "Friendly and polite, enjoys helping others.", ["friendly", "polite", "helpful"], Archetype.INNOCENT),
        ("YCHILD202", "Leo Kim", Ethnicity.EAST_ASIAN, "3'7\"", "Smart and focused, loves puzzles.", ["smart", "focused", "clever"], Archetype.INNOCENT),
        ("YCHILD203", "Ben Alvarez", Ethnicity.LATINO, "3'9\"", "Playful and energetic, loves sports.", ["playful", "energetic", "athletic"], Archetype.INNOCENT),
        ("YCHILD204", "Finn O'Leary", Ethnicity.WHITE, "3'8\"", "Curious and friendly, enjoys nature.", ["curious", "friendly", "adventurous"], Archetype.INNOCENT),
        ("YCHILD205", "Andre Lewis", Ethnicity.BLACK, "3'9\"", "Confident and daring, loves adventure.", ["confident", "daring", "bold"], Archetype.INNOCENT),
    ]
    
    for data in young_child_actors:
        avatar = Avatar(
            id=data[0], name=data[1], category=AvatarCategory.YOUNG_CHILD_ACTOR,
            ethnicity=data[2], height=data[3], backstory=data[4],
            traits=data[5], primary_archetype=data[6],
            secondary_archetypes=[], performance_types=[PerformanceType.FANTASY],
            budget_fit=[BudgetTier.MID, BudgetTier.HIGH, BudgetTier.ULTRA]
        )
        db[avatar.id] = avatar
    
    # =========================================================================
    # YOUNG CHILD ACTRESSES (206-220)
    # =========================================================================
    
    young_child_actresses = [
        ("YCHILDACTRESS206", "Lily Morgan", Ethnicity.WHITE, "3'7\"", "Curious and creative, loves art and stories.", ["curious", "creative", "imaginative"], Archetype.INNOCENT),
        ("YCHILDACTRESS207", "Ava Robinson", Ethnicity.BLACK, "3'8\"", "Friendly and playful, loves music and games.", ["friendly", "playful", "musical"], Archetype.INNOCENT),
        ("YCHILDACTRESS208", "Maya Shah", Ethnicity.SOUTH_ASIAN, "3'7\"", "Intelligent and focused, enjoys puzzles.", ["intelligent", "focused", "studious"], Archetype.INNOCENT),
        ("YCHILDACTRESS209", "Sofia Delgado", Ethnicity.LATINO, "3'8\"", "Playful and outgoing, loves dance.", ["playful", "outgoing", "energetic"], Archetype.INNOCENT),
        ("YCHILDACTRESS210", "Emma Wright", Ethnicity.WHITE, "3'7\"", "Shy but artistic, enjoys drawing.", ["shy", "artistic", "creative"], Archetype.INNOCENT),
        ("YCHILDACTRESS211", "Zara Khan", Ethnicity.MIDDLE_EASTERN, "3'8\"", "Friendly and adventurous, loves exploring.", ["friendly", "adventurous", "curious"], Archetype.INNOCENT),
        ("YCHILDACTRESS212", "Chloe Bennett", Ethnicity.WHITE, "3'7\"", "Curious and playful, loves storytelling.", ["curious", "playful", "imaginative"], Archetype.INNOCENT),
        ("YCHILDACTRESS213", "Aaliyah Brooks", Ethnicity.BLACK, "3'8\"", "Energetic and cheerful, loves outdoor play.", ["energetic", "cheerful", "playful"], Archetype.INNOCENT),
        ("YCHILDACTRESS214", "Isabella Rossi", Ethnicity.WHITE, "3'8\"", "Creative and thoughtful, enjoys music.", ["creative", "thoughtful", "musical"], Archetype.INNOCENT),
        ("YCHILDACTRESS215", "Naomi Park", Ethnicity.EAST_ASIAN, "3'7\"", "Friendly and curious, enjoys puzzles.", ["friendly", "curious", "clever"], Archetype.INNOCENT),
        ("YCHILDACTRESS216", "Layla Hassan", Ethnicity.MIDDLE_EASTERN, "3'8\"", "Playful and empathetic, loves helping others.", ["playful", "empathetic", "kind"], Archetype.INNOCENT),
        ("YCHILDACTRESS217", "Harper Stone", Ethnicity.WHITE, "3'9\"", "Bold and adventurous, loves exploring.", ["bold", "adventurous", "fearless"], Archetype.INNOCENT),
        ("YCHILDACTRESS218", "Mei Lin Chen", Ethnicity.EAST_ASIAN, "3'7\"", "Creative and disciplined, enjoys art.", ["creative", "disciplined", "artistic"], Archetype.INNOCENT),
        ("YCHILDACTRESS219", "Ella Peterson", Ethnicity.WHITE, "3'8\"", "Friendly and outgoing, loves games.", ["friendly", "outgoing", "playful"], Archetype.INNOCENT),
        ("YCHILDACTRESS220", "Skye Anderson", Ethnicity.MIXED, "3'8\"", "Curious and adventurous, loves storytelling.", ["curious", "adventurous", "imaginative"], Archetype.INNOCENT),
    ]
    
    for data in young_child_actresses:
        avatar = Avatar(
            id=data[0], name=data[1], category=AvatarCategory.YOUNG_CHILD_ACTRESS,
            ethnicity=data[2], height=data[3], backstory=data[4],
            traits=data[5], primary_archetype=data[6],
            secondary_archetypes=[], performance_types=[PerformanceType.FANTASY],
            budget_fit=[BudgetTier.MID, BudgetTier.HIGH, BudgetTier.ULTRA]
        )
        db[avatar.id] = avatar
    
    return len(db)


# Auto-extend on import
_extended = False

def ensure_extended():
    global _extended
    if not _extended:
        extend_avatar_database()
        # One avatar database: exact supplied text from the master cast; invented ACTOR021-050 set aside.
        from services.avatar_cast.legacy import sync_old_engine
        sync_old_engine(get_avatar_database())
        _extended = True
