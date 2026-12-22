(function(){
'use strict';
const P=ElysiumProfiles,$=s=>document.querySelector(s),main=$('main');
const node=(tag,label,cls)=>{const n=document.createElement(tag);if(label)n.textContent=label;if(cls)n.className=cls;return n};
const btn=(label,fn)=>{const b=node('button',label);b.type='button';b.onclick=fn;return b};
const KEY='elysium.public.profile.v1',USE='elysium.public.usage.v1';
const get=(key)=>{try{return JSON.parse(localStorage.getItem(key))}catch{return null}};
let profile=P.newProfile();for(const candidate of [window.ElysiumSetup,get(KEY)])if(candidate)try{profile=P.merge(profile,candidate)}catch{}
let usage=get(USE)||{},active='watch',idleTime=0,idleDue=0,drawTimer=0,idleStarted=0,clockTimer=0;
const media=matchMedia('(prefers-reduced-motion: reduce)');
const modes=[['abyss','Abyss','#33355a','#164e55','#b0e7f0'],['obsidian','Obsidian','#442049','#2a3258','#f1bfef'],['stygian','Stygian','#572839','#533139','#efcfa1'],['glacier','Glacier','#22415e','#185068','#c7f7ff'],['viridian','Viridian','#23493a','#27552b','#cdf5b4'],['blackout','Total Blackout','#101015','#24242a','#aaaab1']];
const morePalettes=[
 ['prism','Midnight Prism','#533867','#1e5b71','#b8f0ff'],
 ['ember','Ember Glass','#713c35','#4f253d','#ffcab1'],
 ['ultraviolet','Ultraviolet','#513378','#332451','#e2c8ff'],
 ['meridian','Blue Meridian','#294c74','#234566','#bddefe'],
 ['seafoam','Sea Glass','#215451','#233b53','#b4ffe9'],
 ['obsidian-gold','Obsidian Gold','#514132','#292834','#ffe2a5'],
 ['rose-quartz','Rose Quartz','#694157','#442e65','#ffcee9'],
 ['black-ice','Black Ice','#203952','#1c293e','#e2f9ff'],
 ['lunar','Lunar Graphite','#474c5c','#303043','#e8e6f3'],
 ['hematite','Hematite','#5d2639','#352433','#ffbfce'],
 ['deep-jade','Deep Jade','#1b4d40','#263e4e','#a9f5d6'],
 ['twilight','Twilight Mirror','#372f70','#21394d','#d4ddff'],
];
morePalettes.push(
 ["theme37-1", "Cyberpunk · Neon Crossfire", "#5c5c2f", "#6e3041", "#f2c7cb"],
 ["theme37-2", "Cyberpunk · Electric Streets", "#372f5c", "#306e68", "#c7eef2"],
 ["theme37-3", "Cyberpunk · Sunset in Night City", "#4c5c2f", "#6e3430", "#f2d2c7"],
 ["theme37-4", "God of War · Lake of Nine", "#3e2f5c", "#306a6e", "#c7e7f2"],
 ["theme37-5", "God of War · Torch Against the Storm", "#515c2f", "#6e3032", "#f2cdc7"],
 ["theme37-6", "God of War · Realm Rift", "#472f5c", "#305e6e", "#c7dff2"],
 ["theme37-7", "Halo · Red Team Landing", "#475c2f", "#6e3b30", "#f2d6c7"],
 ["theme37-8", "Halo · Crimson Encounter", "#5c582f", "#6e3046", "#f2c7ce"],
 ["theme37-9", "Halo · Fireteam Muster", "#565c2d", "#6e2d54", "#f2c4c1"],
 ["theme37-10", "Forza · Hangar Run", "#475c2f", "#6e3c30", "#f2d7c7"],
 ["theme37-11", "Forza · Thunder on the Trail", "#452f5c", "#30606e", "#c7e1f2"],
 ["theme37-12", "Forza · Night Drift", "#5c542f", "#6e304c", "#f2c7d2"],
 ["theme37-13", "Valheim · The Longship", "#3b2f5c", "#306e6d", "#c7ebf2"],
 ["theme37-14", "Valheim · Blue Torch Crypt", "#442f5c", "#30626e", "#c7e2f2"],
 ["theme37-15", "Valheim · Lanterns in the Mist", "#2f4c5c", "#306e35", "#c7f2d2"],
 ["theme37-16", "Portal · Aperture Elevator", "#3e2f5c", "#30696e", "#c7e7f2"],
 ["theme37-17", "Portal · Incinerator", "#5b5c2f", "#6e3041", "#f2c7ca"],
 ["theme37-18", "Portal · The Old Facility", "#3e2f5c", "#306b6e", "#c7e8f2"],
 ["theme37-19", "The Witcher · Embers in the Hollow", "#595c2f", "#6e303d", "#f2c7c8"],
 ["theme37-20", "The Witcher · Market Gate", "#405c2f", "#6e4530", "#f2ddc7"],
 ["theme37-21", "The Witcher · Mountain Dusk", "#4f5c2f", "#6e3030", "#f2cfc7"],
 ["theme37-22", "Resident Evil · A Road to Valdelobos", "#312f5c", "#306e60", "#c7f2f1"],
 ["theme37-23", "Resident Evil · Cabin in the Dark", "#465c2f", "#6e3d30", "#f2d8c7"],
 ["theme37-24", "Resident Evil · Lantern Passage", "#435c2f", "#6e4130", "#f2dbc7"],
 ["theme37-25", "Tomb Raider · Festival of Lights", "#4a5c2f", "#6e3830", "#f2d4c7"],
 ["theme37-26", "Tomb Raider · Moonlit Descent", "#352f5c", "#306e66", "#c7f0f2"],
 ["theme37-27", "Tomb Raider · Jaguar Canopy", "#2f375c", "#306e52", "#c7f2e7"],
 ["theme37-28", "Cult of the Lamb · Stained Glass Ritual", "#5b5c2f", "#6e3040", "#f2c7c9"],
 ["theme37-29", "Cult of the Lamb · Crimson Altar", "#5c422f", "#6e3065", "#f2c7e4"],
 ["theme37-30", "Cult of the Lamb · Blue Anchordeep", "#2f335c", "#306e57", "#c7f2ea"],
 ["theme37-31", "Silent Hill · Empty Main Street", "#505c2f", "#6e3031", "#f2cec7"],
 ["theme37-32", "Silent Hill · James in the Dark", "#465c2d", "#6e2d3f", "#f2d3c1"],
 ["theme37-33", "Silent Hill · The Red Pyramid", "#375c2d", "#6e2f2d", "#f2e3c1"],
 ["theme37-34", "The Elder Scrolls · Skyrim: Ember Tundra", "#525c2f", "#6e3034", "#f2ccc7"],
 ["theme37-35", "The Elder Scrolls · Skyrim: The Pine Road", "#465c2f", "#6e3e30", "#f2d8c7"],
 ["theme37-36", "The Elder Scrolls · Skyrim: Riverwood", "#3a5c2f", "#6e4d30", "#f2e3c7"],
 ["theme37-37", "Metroid · Temple Run", "#445c2f", "#6e4030", "#f2dac7"],
 ["theme37-38", "Metroid · Psychic Charge", "#432f5c", "#30636e", "#c7e3f2"],
 ["theme37-39", "Metroid · Beyond the Canopy", "#475c2f", "#6e3b30", "#f2d7c7"],
 ["theme37-40", "Super Mario · Bowser’s Carnival", "#2f5c58", "#466e30", "#cef2c7"],
 ["theme37-41", "Super Mario · Brothers in the Spotlight", "#442f5c", "#30616e", "#c7e1f2"],
 ["theme37-42", "Super Mario · Blossom Island", "#445c2f", "#6e3f30", "#f2d9c7"],
 ["theme37-43", "The Legend of Zelda · Against the Construct", "#495c2f", "#6e3930", "#f2d5c7"],
 ["theme37-44", "The Legend of Zelda · Light in the Depths", "#2f3d5c", "#306e4a", "#c7f2e1"],
 ["theme37-45", "The Legend of Zelda · The Deep Descent", "#3a5c2d", "#6e2d30", "#f2dfc1"],
 ["theme37-46", "Grand Theft Auto · The Robbery", "#542f5c", "#304c6e", "#c7d2f2"],
 ["theme37-47", "Grand Theft Auto · Sunset Getaway", "#5c3e2f", "#6e306b", "#f2c7e8"],
 ["theme37-48", "Grand Theft Auto · Jack of Hearts", "#3c2f5c", "#306d6e", "#c7eaf2"],
 ["theme37-49", "Grand Theft Auto · Ambrosia Postcard", "#565c2f", "#6e3039", "#f2c8c7"],
 ["theme37-50", "Need for Speed · M3 GTR: Neon Garage", "#422f5c", "#30646e", "#c7e4f2"],
 ["theme37-51", "Need for Speed · M3 GTR: Crimson Workshop", "#522f5c", "#304e6e", "#c7d4f2"],
 ["theme37-52", "Need for Speed · M3 GTR: Overhead Lights", "#442d5c", "#2d6e5d", "#c1dff2"],
 ["theme37-53", "Xbox · Xbox Nexus", "#2f5c45", "#616e30", "#e1f2c7"],
 ["theme37-54", "Studio Ghibli · Blue Hollow", "#352f5c", "#306e64", "#c7f1f2"],
 ["theme37-55", "Studio Ghibli · Skyfire", "#4a5c2a", "#6e2a64", "#f2cabb"],
 ["theme37-56", "Studio Ghibli · Catbus at Night", "#3e5c2d", "#6e2d34", "#f2dcc1"],
 ["theme37-57", "Studio Ghibli · Picnic Under the Trees", "#2f385c", "#306e50", "#c7f2e5"],
 ["theme37-58", "Studio Ghibli · A Parcel for Kiki", "#525c2f", "#6e3035", "#f2ccc7"],
 ["theme37-59", "Studio Ghibli · Seaplane Grandstand", "#312f5c", "#306e5f", "#c7f2f0"],
 ["theme37-60", "Studio Ghibli · Forest of the Kodama", "#2f365c", "#306e52", "#c7f2e7"],
 ["theme37-61", "Studio Ghibli · San and Moro", "#5c5a2f", "#6e3044", "#f2c7cc"],
 ["theme37-62", "Studio Ghibli · No-Face’s Feast", "#585c2f", "#6e303c", "#f2c7c7"],
 ["theme37-63", "Studio Ghibli · Chihiro and Haku", "#515c2d", "#6e2d4f", "#f2c7c1"],
 ["theme37-64", "Studio Ghibli · Sophie and the Burning City", "#5c5a2f", "#6e3043", "#f2c7cc"],
 ["theme37-65", "Studio Ghibli · The Golden Reef", "#302f5c", "#306e5f", "#c7f2f0"],
 ["theme37-66", "Studio Ghibli · Moon Over the Sea", "#502f5c", "#30526e", "#c7d6f2"],
 ["theme37-67", "Studio Ghibli · Moonlit Arches", "#382f5c", "#306e69", "#c7eef2"],
 ["theme37-68", "Studio Ghibli · Marnie’s Sitting Room", "#392d5c", "#2d6e4e", "#c1e9f2"],
 ["theme37-69", "Studio Ghibli · Lightning Over the Tower", "#5c2f4e", "#33306e", "#d0c7f2"],
 ["theme37-70", "Studio Ghibli · The Bone Canopy", "#2f5c3a", "#6e6c30", "#ebf2c7"],
 ["theme37-71", "PlayStation · The Last of Us: Overgrown Trail", "#2d5c43", "#6e5c2d", "#dff2c1"],
 ["theme37-72", "PlayStation · The Last of Us: Ellie in Blue", "#3d2f5c", "#306b6e", "#c7e8f2"],
 ["theme37-73", "PlayStation · Ghost of Tsushima: Ink and Steel", "#5c532f", "#6e304e", "#f2c7d4"],
 ["theme37-74", "Pokémon · Pokémon XD: Shadow Lugia", "#5c2f53", "#30356e", "#cbc7f2"],
 ["theme37-75", "Pokémon · Pokémon XD: Violet Silhouette", "#552f5c", "#304b6e", "#c7d2f2"],
 ["theme37-76", "Bloodborne · The Wheel Hunter", "#3c2f5c", "#306d6e", "#c7e9f2"],
 ["theme37-77", "Blade Runner · Officer K in Neon", "#5c352f", "#65306e", "#f2c7f0"],
 ["theme37-78", "Blade Runner · Chadeisson Skyline", "#412d5c", "#2d6e59", "#c1e3f2"],
 ["theme37-79", "Bloodborne · Yharnam at Daybreak", "#485c2f", "#6e3a30", "#f2d6c7"],
 ["theme37-80", "Minecraft · Blockworld Wilderness", "#412f5c", "#30666e", "#c7e4f2"]
);

morePalettes.push(
 ["theme38-1", "Cyberpunk · Cyberpunk Neon", "#46236b", "#034754", "#adc7cf"],
 ["theme38-2", "Cyberpunk · Cyberpunk Neon · Night Ride", "#713957", "#2e413f", "#f2e3db"],
 ["theme38-3", "Cyberpunk · Cyberpunk Neon · Quadra Garage", "#394c7c", "#2c6578", "#d3e5f7"],
 ["theme38-4", "The Legend of Zelda · Zelda • Twilight Realm", "#274c41", "#473a20", "#c4c2bd"],
 ["theme38-5", "The Legend of Zelda · Zelda · Link Above Hyrule", "#604f41", "#533a23", "#f2e3db"],
 ["theme38-6", "The Legend of Zelda · Zelda · Sky Islands", "#325d64", "#535e59", "#d3e5f7"],
 ["theme38-7", "Metroid · Metroid • Phazon", "#173e75", "#035563", "#adccd5"],
 ["theme38-8", "Metroid · Metroid · Samus in the Hangar", "#57485c", "#2e4a48", "#f2e3db"],
 ["theme38-9", "Metroid · Metroid · Space Pirate Lab", "#245982", "#2c6e80", "#d3e5f7"],
 ["theme38-10", "Super Mario · Mario • Rainbow Road", "#532150", "#1e376d", "#b6c1d8"],
 ["theme38-11", "Super Mario · Mario · Mario Kart Stadium", "#783848", "#3d394d", "#f2e3db"],
 ["theme38-12", "Super Mario · Mario · Cloudtop Cruise", "#414a72", "#3c5c85", "#d3e5f7"],
 ["theme38-13", "Pokémon · Pokémon • Lavender Town", "#493169", "#22304b", "#b7becc"],
 ["theme38-14", "Pokémon · Pokémon · Gengar’s Grin", "#724156", "#3e353a", "#f2e3db"],
 ["theme38-15", "Pokémon · Pokémon · Gengar’s Haunted Woods", "#3d507a", "#3e5872", "#d3e5f7"],
 ["theme38-16", "PlayStation · PlayStation · 30th Anniversary", "#152c67", "#25436e", "#b8c5d8"],
 ["theme38-17", "PlayStation · PlayStation · Stray’s Neon Alley", "#563e55", "#403f4e", "#f2e3db"],
 ["theme38-18", "PlayStation · PlayStation · Forbidden West", "#274f7c", "#406387", "#d3e5f7"],
 ["theme38-19", "Bloodborne · Bloodborne • Yharnam", "#4f242c", "#2b3543", "#bac0c9"],
 ["theme38-20", "Bloodborne · Bloodborne · Hunter’s Passage", "#763a35", "#433836", "#f2e3db"],
 ["theme38-21", "Bloodborne · Bloodborne · Hunter’s Dream", "#404b5f", "#435b6d", "#d3e5f7"],
 ["theme38-22", "God of War · God of War • Fimbulwinter", "#2b3c53", "#572729", "#cabcc1"],
 ["theme38-23", "God of War · God of War · Sunlit Realm", "#63474a", "#5c3028", "#f2e3db"],
 ["theme38-24", "God of War · God of War · Moonlit Realm", "#35546e", "#5d535e", "#d3e5f7"],
 ["theme38-25", "Xbox · Xbox · Arcade Escalators", "#204b23", "#14342d", "#b2c0c2"],
 ["theme38-26", "Xbox · Xbox · Elevator District", "#5d4f31", "#373729", "#f2e3db"],
 ["theme38-27", "Xbox · Xbox · Gamer Balloon", "#2a5c59", "#355a60", "#d3e5f7"],
 ["theme38-28", "Halo · Halo • Forerunner", "#253f6b", "#184958", "#b4c7d1"],
 ["theme38-29", "Halo · Halo · Monitor at Dusk", "#604857", "#394242", "#f2e3db"],
 ["theme38-30", "Halo · Halo · Airborne Over the Canyon", "#2d587c", "#386679", "#d3e5f7"],
 ["theme38-31", "Forza · Forza • Night Drive", "#61244e", "#1e3561", "#b6c0d4"],
 ["theme38-32", "Forza · Forza · City Night Run", "#803a47", "#3d3847", "#f2e3db"],
 ["theme38-33", "Forza · Forza · Rain Race", "#474b70", "#3c5b7e", "#d3e5f7"],
 ["theme38-34", "Need for Speed · NFS Most Wanted", "#162330", "#3d5e82", "#c1cedf"],
 ["theme38-35", "Need for Speed · NFS Most Wanted · M3 GTR Tail Lights", "#573938", "#4d4e59", "#f2e3db"],
 ["theme38-36", "Need for Speed · NFS Most Wanted · Under the Hood", "#294e66", "#4d7392", "#d3e5f7"],
 ["theme38-37", "Valheim · Valheim • Northern Lights", "#1a4b44", "#253158", "#b8bfd1"],
 ["theme38-38", "Valheim · Valheim · Forest Campfire", "#594f42", "#403541", "#f2e3db"],
 ["theme38-39", "Valheim · Valheim · Aurora Stag", "#295c6b", "#405979", "#d3e5f7"],
 ["theme38-40", "Minecraft · Minecraft • Deep Dark", "#163f3e", "#153e54", "#b3c3cf"],
 ["theme38-41", "Minecraft · Minecraft · Nether Depths", "#57493f", "#383c3f", "#f2e3db"],
 ["theme38-42", "Minecraft · Minecraft · The Pale Garden", "#255768", "#366078", "#d3e5f7"],
 ["theme38-43", "Portal · Portal • Aperture After Dark", "#1c3c63", "#58351c", "#cac0bc"],
 ["theme38-44", "Portal · Portal · Overgrown Test Chamber", "#5b4753", "#5c3820", "#f2e3db"],
 ["theme38-45", "Portal · Portal · Wheatley’s Eye", "#2f5673", "#5d5b57", "#d3e5f7"],
 ["theme38-46", "The Witcher · The Witcher", "#1b1c21", "#68333c", "#cfc0c7"],
 ["theme38-47", "The Witcher · The Witcher · Skellige Crossing", "#5a352f", "#653632", "#f2e3db"],
 ["theme38-48", "The Witcher · The Witcher · Swamp Light", "#2f4759", "#665a69", "#d3e5f7"],
 ["theme38-49", "Grand Theft Auto · GTA VI", "#1f1a32", "#8c436d", "#dcc5d8"],
 ["theme38-50", "Grand Theft Auto · GTA VI · Vice City Rooftop", "#5c3538", "#793f4d", "#f2e3db"],
 ["theme38-51", "Grand Theft Auto · GTA VI · Motel at Sunset", "#344865", "#7b6385", "#d3e5f7"],
 ["theme38-52", "Blade Runner · Blade Runner", "#171c24", "#8e5e37", "#ddcec5"],
 ["theme38-53", "Blade Runner · Blade Runner · Approach to the City", "#583531", "#7a4e2f", "#f2e3db"],
 ["theme38-54", "Blade Runner · Blade Runner · Neon Oracle", "#314b5a", "#7d7366", "#d3e5f7"],
 ["theme38-55", "Resident Evil · Resident Evil", "#1c1a1e", "#852c37", "#d9bdc5"],
 ["theme38-56", "Resident Evil · Resident Evil · Valdelobos Village", "#5b342e", "#75332f", "#f2e3db"],
 ["theme38-57", "Resident Evil · Resident Evil · Blue Approach", "#334558", "#775666", "#d3e5f7"],
 ["theme38-58", "Cyberpunk · Cyberpunk 2077", "#1a272d", "#918a2e", "#dedec2"],
 ["theme38-59", "Cyberpunk · Cyberpunk 2077 · Neon Market", "#593b36", "#7c662b", "#f2e3db"],
 ["theme38-60", "Cyberpunk · Cyberpunk 2077 · Wall of Echoes", "#32545d", "#7e8d61", "#d3e5f7"],
 ["theme38-61", "The Legend of Zelda · Majora’s Mask", "#281a38", "#684a88", "#d0c7e1"],
 ["theme38-62", "The Legend of Zelda · Majora’s Mask · Fierce Deity", "#61353c", "#65435c", "#f2e3db"],
 ["theme38-63", "The Legend of Zelda · Majora’s Mask · Mask in the Dark", "#35496a", "#676795", "#d3e5f7"],
 ["theme38-64", "The Legend of Zelda · Ocarina of Time", "#192e23", "#75693b", "#d4d2c7"],
 ["theme38-65", "The Legend of Zelda · Ocarina of Time · Kokiri Forest", "#593f30", "#6d5432", "#f2e3db"],
 ["theme38-66", "The Legend of Zelda · Ocarina of Time · Riding to Death Mountain", "#2f545a", "#6e7968", "#d3e5f7"],
 ["theme38-67", "Pokémon · Pokémon Emerald", "#11302c", "#2c8668", "#bbdcd6"],
 ["theme38-68", "Pokémon · Pokémon Emerald · Hoenn Sky Battle", "#554035", "#44644a", "#f2e3db"],
 ["theme38-69", "Pokémon · Pokémon Emerald · Mega Rayquaza", "#265862", "#438a83", "#d3e5f7"],
 ["theme38-70", "Pokémon · Rayquaza", "#143022", "#518953", "#c8ddcf"],
 ["theme38-71", "Pokémon · Rayquaza · Storm Above Hoenn", "#574030", "#58653e", "#f2e3db"],
 ["theme38-72", "Pokémon · Rayquaza · Canyon Flight", "#2b575c", "#598b76", "#d3e5f7"],
 ["theme38-73", "Pokémon · Absol", "#1c263b", "#8592ad", "#d9e0ee"],
 ["theme38-74", "Pokémon · Absol · Neon Eclipse", "#5b3b3e", "#756a71", "#f2e3db"],
 ["theme38-75", "Pokémon · Absol · Ruined City", "#33546f", "#7791ab", "#d3e5f7"],
 ["theme38-76", "Tomb Raider · Cenote Ruins", "#454e3b", "#8e7247", "#e4e0d7"],
 ["theme38-77", "Tomb Raider · Green Hell", "#4a483c", "#815d45", "#e0dbd7"],
 ["theme38-78", "Tomb Raider · Signal Fire", "#2b4646", "#5d635d", "#d7dddc"],
 ["theme38-79", "Cult of the Lamb · Blood Moon", "#5a273b", "#833243", "#ebdbd8"],
 ["theme38-80", "Cult of the Lamb · Old Faith", "#5d303e", "#7c3e44", "#eaded8"],
 ["theme38-81", "Cult of the Lamb · Astral Sermon", "#413048", "#57445b", "#e1e0de"],
 ["theme38-82", "Pokémon · XD: Gale of Darkness", "#362f4f", "#504777", "#dbd8ee"],
 ["theme38-83", "Pokémon · XD: Cipher Twilight", "#463446", "#63485d", "#e0d8e7"],
 ["theme38-84", "Pokémon · XD: Orre After Dark", "#2c334e", "#3e4e73", "#d7daed"],
 ["theme38-85", "Silent Hill · Silent Hill 2: Fogbound", "#404549", "#576166", "#dee2e3"],
 ["theme38-86", "Silent Hill · Silent Hill 2: Black Corridor", "#4e4343", "#675454", "#e2dfdf"],
 ["theme38-87", "Silent Hill · Silent Hill 2: Candlewake", "#34424c", "#425a6c", "#d9e1e4"],
 ["theme38-88", "The Elder Scrolls · Skyrim: Nordic Frost", "#31434e", "#4f6576", "#d7e2ea"],
 ["theme38-89", "The Elder Scrolls · Skyrim: Rift Ember", "#414045", "#62565c", "#dcdee4"],
 ["theme38-90", "The Elder Scrolls · Skyrim: Pinewatch", "#273f4d", "#3e5d73", "#d3dfea"],
 ["theme38-91", "Studio Ghibli · Nausicaä of the Valley of the Wind", "#224956", "#4d7472", "#e3f0e1"],
 ["theme38-92", "Studio Ghibli · Castle in the Sky", "#1d3e51", "#3d5f66", "#efe8db"],
 ["theme38-93", "Studio Ghibli · My Neighbor Totoro", "#284c35", "#5d6342", "#e6f3e2"],
 ["theme38-94", "Studio Ghibli · Grave of the Fireflies", "#35292e", "#714740", "#f4e6da"],
 ["theme38-95", "Studio Ghibli · Kiki’s Delivery Service", "#333855", "#63435d", "#f3e7ee"],
 ["theme38-96", "Studio Ghibli · Only Yesterday", "#47412d", "#68543d", "#f1eadd"],
 ["theme38-97", "Studio Ghibli · Porco Rosso", "#293d46", "#683b3e", "#f2e7e4"],
 ["theme38-98", "Studio Ghibli · Ocean Waves", "#1d3946", "#325468", "#e1eef5"],
 ["theme38-99", "Studio Ghibli · Pom Poko", "#2c4132", "#58503c", "#ebebdf"],
 ["theme38-100", "Studio Ghibli · Whisper of the Heart", "#4c374d", "#5c516c", "#f1e9d8"],
 ["theme38-101", "Studio Ghibli · Princess Mononoke", "#1d4236", "#435e4b", "#e5eee5"],
 ["theme38-102", "Studio Ghibli · My Neighbors the Yamadas", "#565148", "#646461", "#f1eff1"],
 ["theme38-103", "Studio Ghibli · Spirited Away", "#461e39", "#813345", "#f1e8d8"],
 ["theme38-104", "Studio Ghibli · The Cat Returns", "#44334d", "#4d3767", "#f4e9de"],
 ["theme38-105", "Studio Ghibli · Howl’s Moving Castle", "#292e48", "#48586c", "#f6ebe5"],
 ["theme38-106", "Studio Ghibli · Tales from Earthsea", "#243c46", "#485855", "#efece6"],
 ["theme38-107", "Studio Ghibli · Ponyo", "#193e55", "#446979", "#f4e4e2"],
 ["theme38-108", "Studio Ghibli · Arrietty", "#2c432b", "#5e6940", "#ebf1e3"],
 ["theme38-109", "Studio Ghibli · From Up on Poppy Hill", "#34414c", "#625749", "#f4ede5"],
 ["theme38-110", "Studio Ghibli · The Wind Rises", "#2c4955", "#656f76", "#f2ede4"],
 ["theme38-111", "Studio Ghibli · The Tale of the Princess Kaguya", "#533d46", "#745e6d", "#f4f1f3"],
 ["theme38-112", "Studio Ghibli · When Marnie Was There", "#23434e", "#4d5e6c", "#eae9fa"],
 ["theme38-113", "Studio Ghibli · The Red Turtle", "#2e4d4e", "#864f43", "#efe1db"],
 ["theme38-114", "Studio Ghibli · Earwig and the Witch", "#443750", "#68476a", "#f3e9dd"],
 ["theme38-115", "Studio Ghibli · The Boy and the Heron", "#224040", "#525b60", "#eeeee8"],
 ["theme38-116", "Studio Ghibli · My Neighbor Totoro · Rainy Evening", "#2c4a40", "#545b49", "#e7ebd6"],
 ["theme38-117", "Studio Ghibli · Spirited Away · Beyond the Bathhouse", "#432843", "#6e384c", "#efe3ce"],
 ["theme38-118", "Studio Ghibli · Howl’s Moving Castle · Gilded Rooftops", "#2d344e", "#445368", "#f3e6d8"],
 ["theme38-119", "Studio Ghibli · Kiki’s Delivery Service · Night Window", "#353b57", "#58445d", "#f1e3df"],
 ["theme38-120", "Studio Ghibli · Ponyo · Lily Cover", "#214057", "#416072", "#f1e0d6"],
 ["theme38-121", "Studio Ghibli · Princess Mononoke · Hearthlight", "#244340", "#405850", "#e6e8d8"],
 ["theme38-202", "Cyberpunk · Night City from Below", "#2f3e5c", "#306e6d", "#c7eef2"],
 ["theme38-203", "God of War · The Ancient Temple", "#575c2f", "#6e4c30", "#f2dfc7"],
 ["theme38-204", "God of War · Shield and Ember", "#5c502f", "#6e3530", "#f2cfc7"],
 ["theme38-205", "God of War · Icy Duel", "#332f5c", "#30546e", "#c7dcf2"],
 ["theme38-206", "God of War · Lakeside Vista", "#2d325c", "#2d6e5d", "#c1e3f2"],
 ["theme38-207", "Forza · Dunes and Dust", "#5c4c2f", "#6e3031", "#f2cac7"],
 ["theme38-208", "Forza · Corvette Town Run", "#5c4f2f", "#6e3330", "#f2cdc7"],
 ["theme38-209", "Forza · Scarlet Street", "#5c522f", "#6e3830", "#f2d1c7"],
 ["theme38-210", "Forza · Snowbound Trail", "#2f325c", "#305d6e", "#c7e2f2"],
 ["theme38-211", "Valheim · Sailing at Dawn", "#5c4c2f", "#6e3031", "#f2cbc7"],
 ["theme38-212", "Valheim · Forest Troll", "#2f425c", "#306e68", "#c7f2f2"],
 ["theme38-213", "Valheim · The Northern Sentinel", "#2f4d5c", "#306e59", "#c7f2e8"],
 ["theme38-214", "Valheim · The Fiery Portal", "#5c562d", "#6e2d3e", "#f2cfc1"],
 ["theme38-215", "Portal · Red Laser Atrium", "#5c4a2f", "#6e3034", "#f2c8c7"],
 ["theme38-216", "Portal · The Testing Floor", "#5c502f", "#6e3630", "#f2cfc7"],
 ["theme38-217", "Portal · Aperture Machinery", "#5c522f", "#6e3830", "#f2d0c7"],
 ["theme38-218", "Portal · Suspended Platforms", "#2f415c", "#306e6a", "#c7f1f2"],
 ["theme38-219", "The Witcher · The Griffin Hunt", "#5c5b2f", "#6e4430", "#f2d9c7"],
 ["theme38-220", "The Witcher · Ciri at the Hearth", "#5c4e2f", "#6e3230", "#f2ccc7"],
 ["theme38-221", "The Witcher · The Castle Walls", "#585c2a", "#6e2a4d", "#f2d7bb"],
 ["theme38-222", "The Witcher · Mountain Crossing", "#2d425c", "#2d6e48", "#c1f2f1"],
 ["theme38-223", "Resident Evil · Leon at the Window", "#2f3c5c", "#306a6e", "#c7ecf2"],
 ["theme38-224", "Resident Evil · Sparks and Steel", "#5c482f", "#6e3036", "#f2c7c7"],
 ["theme38-225", "Resident Evil · Village Shadows", "#5c502f", "#6e3530", "#f2cec7"],
 ["theme38-226", "Resident Evil · Ashley’s Vigil", "#5c442f", "#6e303c", "#f2c7cb"],
 ["theme38-227", "Tomb Raider · Jungle Ambush", "#2f435c", "#306e67", "#c7f2f2"],
 ["theme38-228", "Tomb Raider · Lara in the Ruins", "#5c592f", "#6e4230", "#f2d7c7"],
 ["theme38-229", "Tomb Raider · Cliffside Climb", "#5c532f", "#6e3930", "#f2d1c7"],
 ["theme38-230", "Tomb Raider · Ancient City", "#2f5c38", "#4c6e30", "#d6f2c7"],
 ["theme38-231", "Cult of the Lamb · Infernal Arena", "#5c372f", "#6e304e", "#f2c7d8"],
 ["theme38-232", "Cult of the Lamb · Stone Circle", "#5c472f", "#6e3037", "#f2c7c7"],
 ["theme38-233", "Cult of the Lamb · Crimson Cavern", "#5c2f35", "#6e3062", "#f2c7e6"],
 ["theme38-234", "Cult of the Lamb · Emerald Depths", "#2f515c", "#306e54", "#c7f2e4"],
 ["theme38-235", "Grand Theft Auto · Leonida Sunset", "#5c3a2f", "#6e3049", "#f2c7d4"],
 ["theme38-236", "Grand Theft Auto · Cal Hampton", "#5c3c2f", "#6e3046", "#f2c7d2"],
 ["theme38-237", "Grand Theft Auto · The Club Queens", "#2f435c", "#306e66", "#c7f2f1"],
 ["theme38-238", "Halo · Spartans on the Ridge", "#5c5a2d", "#6e2d38", "#f2d4c1"],
 ["theme38-239", "Halo · Golden Spartan", "#5c512d", "#6e2d43", "#f2ccc1"],
 ["theme38-240", "Halo · Covenant Flyover", "#535c2f", "#6e5230", "#f2e2c7"],
 ["theme38-241", "Halo · Reach at Night", "#2f445c", "#306e66", "#c7f2f1"],
 ["theme38-242", "Need for Speed · Unbound: Midnight Scramble", "#2f3f5c", "#306e6c", "#c7eff2"],
 ["theme38-243", "Need for Speed · Unbound: Underground Garage", "#5c492f", "#6e3035", "#f2c7c7"],
 ["theme38-244", "Need for Speed · Heat: Rain-soaked Palms", "#4e5c2f", "#6e305f", "#f2e7c7"],
 ["theme38-245", "Need for Speed · Heat: Lakeside Motel", "#322f5c", "#30546e", "#c7dcf2"],
 ["theme38-246", "Minecraft · Dungeons: Lava Bridge", "#5c412f", "#6e303f", "#f2c7cd"],
 ["theme38-247", "Minecraft · Dungeons: The Frosted Fortress", "#5c3d2f", "#6e3045", "#f2c7d2"],
 ["theme38-248", "Minecraft · Dungeons: Arcane Beam", "#5b5c2d", "#6e2d34", "#f2d7c1"],
 ["theme38-249", "Minecraft · Dungeons: Blue Cavern", "#2f405c", "#306e6b", "#c7f0f2"],
 ["theme38-250", "Minecraft · Dungeons: Golden Ruins", "#5c4b2f", "#6e3032", "#f2cac7"],
 ["theme38-251", "Minecraft · Legends: Floodplain", "#2f455c", "#306e64", "#c7f2ef"],
 ["theme38-252", "Xbox · Ori: The Forest Awakens", "#5b5c2f", "#6e4730", "#f2dbc7"],
 ["theme38-253", "Xbox · Ori: Blue Moonlight", "#2f345c", "#305f6e", "#c7e4f2"],
 ["theme38-254", "Xbox · Ori: Forgotten Gateway", "#595c2f", "#6e4930", "#f2ddc7"],
 ["theme38-255", "Xbox · Grounded: Into the Cave", "#2f375c", "#30636e", "#c7e7f2"],
 ["theme38-256", "Xbox · Sea of Thieves: Tall Ships", "#2f415c", "#306e69", "#c7f1f2"],
 ["theme38-257", "Xbox · Sea of Thieves: The Emerald Skull", "#5c5c2d", "#6e2d35", "#f2d6c1"],
 ["theme38-258", "Silent Hill · Silent Hill f: Crimson Path", "#5c3c2f", "#6e3047", "#f2c7d3"],
 ["theme38-259", "Silent Hill · Silent Hill f: Shrine at Night", "#5c552d", "#6e2d3f", "#f2cfc1"],
 ["theme38-260", "Silent Hill · Silent Hill f: Empty Alley", "#2d375c", "#2d6e57", "#c1e7f2"],
 ["theme38-261", "Silent Hill · Silent Hill f: Firelight", "#5c5c2a", "#6e2a52", "#f2d3bb"],
 ["theme38-262", "The Elder Scrolls · Oblivion: Imperial Vista", "#575c2f", "#6e4c30", "#f2dec7"],
 ["theme38-263", "The Elder Scrolls · Oblivion: Daedric Hall", "#5c512f", "#6e3730", "#f2d0c7"],
 ["theme38-264", "The Elder Scrolls · Oblivion: The Gate", "#5c472f", "#6e3038", "#f2c7c8"],
 ["theme38-265", "The Elder Scrolls · Oblivion: Woodland", "#595c2a", "#6e2a4e", "#f2d7bb"],
 ["theme38-266", "PlayStation · Ghost of Tsushima: Black Ink", "#5c362f", "#6e304f", "#f2c7d8"],
 ["theme38-267", "PlayStation · Ghost of Tsushima: The Sword Saint", "#5c452d", "#6e2d55", "#f2c1c4"],
 ["theme38-268", "PlayStation · Ghost of Tsushima: Ghost Portrait", "#5c4f2a", "#6e2a65", "#f2c4bb"],
 ["theme38-269", "Bloodborne · Hunter Under Moonlight", "#322f5c", "#30556e", "#c7dcf2"],
 ["theme38-270", "Bloodborne · Gothic Night", "#2d355c", "#2d6e59", "#c1e6f2"],
 ["theme38-271", "Bloodborne · Nightmare Hunt", "#5c542f", "#6e3a30", "#f2d2c7"],
 ["theme38-272", "Bloodborne · Yharnam Dusk", "#2f3d5c", "#306c6e", "#c7edf2"],
 ["theme38-273", "Bloodborne · Forbidden Woods", "#2f595c", "#306e49", "#c7f2dc"],
 ["theme38-274", "Blade Runner · City Shadows", "#2f425c", "#306e69", "#c7f2f2"],
 ["theme38-275", "Blade Runner · Joi and Officer K", "#2f3a5c", "#30676e", "#c7eaf2"],
 ["theme38-276", "Blade Runner · Spinner in the Mist", "#2f495c", "#306e5e", "#c7f2eb"],
 ["theme38-277", "Blade Runner · Chadeisson: Future City", "#2d305c", "#2d6e62", "#c1e0f2"],
 ["theme38-278", "Metroid · Samus among the Stars", "#2f3b5c", "#30696e", "#c7ebf2"],
 ["theme38-279", "Metroid · Dread: The E.M.M.I.", "#5c502d", "#6e2d46", "#f2cbc1"],
 ["theme38-280", "Metroid · Dread: Crimson Battle", "#5c3d2f", "#6e3045", "#f2c7d1"],
 ["theme38-281", "Metroid · Beyond: Crystal Cavern", "#2f305c", "#305a6e", "#c7e0f2"],
 ["theme38-282", "Super Mario · Galaxy: Cloudflight", "#2f3b5c", "#306a6e", "#c7ecf2"],
 ["theme38-283", "Super Mario · Galaxy: Rosalina’s Observatory", "#2f2f5c", "#30586e", "#c7dff2"],
 ["theme38-284", "Super Mario · Galaxy: Boo Mansion", "#5c5b2a", "#6e2a54", "#f2d2bb"],
 ["theme38-285", "Super Mario · Odyssey: The Lost Dinosaur", "#2f4b5c", "#306e5b", "#c7f2ea"],
 ["theme38-286", "Blade Runner · Chadeisson: City Canyon", "#342d5c", "#2d6c6e", "#c1d5f2"],
 ["theme38-287", "PlayStation · Ghost of Tsushima: The Island Wind", "#5c562f", "#6e3d30", "#f2d4c7"]
);
const franchiseModes={"theme38-1":"Cyberpunk","theme38-2":"Cyberpunk","theme38-3":"Cyberpunk","theme38-4":"The Legend of Zelda","theme38-5":"The Legend of Zelda","theme38-6":"The Legend of Zelda","theme38-7":"Metroid","theme38-8":"Metroid","theme38-9":"Metroid","theme38-10":"Super Mario","theme38-11":"Super Mario","theme38-12":"Super Mario","theme38-13":"Pokémon","theme38-14":"Pokémon","theme38-15":"Pokémon","theme38-16":"PlayStation","theme38-17":"PlayStation","theme38-18":"PlayStation","theme38-19":"Bloodborne","theme38-20":"Bloodborne","theme38-21":"Bloodborne","theme38-22":"God of War","theme38-23":"God of War","theme38-24":"God of War","theme38-25":"Xbox","theme38-26":"Xbox","theme38-27":"Xbox","theme38-28":"Halo","theme38-29":"Halo","theme38-30":"Halo","theme38-31":"Forza","theme38-32":"Forza","theme38-33":"Forza","theme38-34":"Need for Speed","theme38-35":"Need for Speed","theme38-36":"Need for Speed","theme38-37":"Valheim","theme38-38":"Valheim","theme38-39":"Valheim","theme38-40":"Minecraft","theme38-41":"Minecraft","theme38-42":"Minecraft","theme38-43":"Portal","theme38-44":"Portal","theme38-45":"Portal","theme38-46":"The Witcher","theme38-47":"The Witcher","theme38-48":"The Witcher","theme38-49":"Grand Theft Auto","theme38-50":"Grand Theft Auto","theme38-51":"Grand Theft Auto","theme38-52":"Blade Runner","theme38-53":"Blade Runner","theme38-54":"Blade Runner","theme38-55":"Resident Evil","theme38-56":"Resident Evil","theme38-57":"Resident Evil","theme38-58":"Cyberpunk","theme38-59":"Cyberpunk","theme38-60":"Cyberpunk","theme38-61":"The Legend of Zelda","theme38-62":"The Legend of Zelda","theme38-63":"The Legend of Zelda","theme38-64":"The Legend of Zelda","theme38-65":"The Legend of Zelda","theme38-66":"The Legend of Zelda","theme38-67":"Pokémon","theme38-68":"Pokémon","theme38-69":"Pokémon","theme38-70":"Pokémon","theme38-71":"Pokémon","theme38-72":"Pokémon","theme38-73":"Pokémon","theme38-74":"Pokémon","theme38-75":"Pokémon","theme38-76":"Tomb Raider","theme38-77":"Tomb Raider","theme38-78":"Tomb Raider","theme38-79":"Cult of the Lamb","theme38-80":"Cult of the Lamb","theme38-81":"Cult of the Lamb","theme38-82":"Pokémon","theme38-83":"Pokémon","theme38-84":"Pokémon","theme38-85":"Silent Hill","theme38-86":"Silent Hill","theme38-87":"Silent Hill","theme38-88":"The Elder Scrolls","theme38-89":"The Elder Scrolls","theme38-90":"The Elder Scrolls","theme38-91":"Studio Ghibli","theme38-92":"Studio Ghibli","theme38-93":"Studio Ghibli","theme38-94":"Studio Ghibli","theme38-95":"Studio Ghibli","theme38-96":"Studio Ghibli","theme38-97":"Studio Ghibli","theme38-98":"Studio Ghibli","theme38-99":"Studio Ghibli","theme38-100":"Studio Ghibli","theme38-101":"Studio Ghibli","theme38-102":"Studio Ghibli","theme38-103":"Studio Ghibli","theme38-104":"Studio Ghibli","theme38-105":"Studio Ghibli","theme38-106":"Studio Ghibli","theme38-107":"Studio Ghibli","theme38-108":"Studio Ghibli","theme38-109":"Studio Ghibli","theme38-110":"Studio Ghibli","theme38-111":"Studio Ghibli","theme38-112":"Studio Ghibli","theme38-113":"Studio Ghibli","theme38-114":"Studio Ghibli","theme38-115":"Studio Ghibli","theme38-116":"Studio Ghibli","theme38-117":"Studio Ghibli","theme38-118":"Studio Ghibli","theme38-119":"Studio Ghibli","theme38-120":"Studio Ghibli","theme38-121":"Studio Ghibli","theme37-1":"Cyberpunk","theme37-2":"Cyberpunk","theme37-3":"Cyberpunk","theme37-4":"God of War","theme37-5":"God of War","theme37-6":"God of War","theme37-7":"Halo","theme37-8":"Halo","theme37-9":"Halo","theme37-10":"Forza","theme37-11":"Forza","theme37-12":"Forza","theme37-13":"Valheim","theme37-14":"Valheim","theme37-15":"Valheim","theme37-16":"Portal","theme37-17":"Portal","theme37-18":"Portal","theme37-19":"The Witcher","theme37-20":"The Witcher","theme37-21":"The Witcher","theme37-22":"Resident Evil","theme37-23":"Resident Evil","theme37-24":"Resident Evil","theme37-25":"Tomb Raider","theme37-26":"Tomb Raider","theme37-27":"Tomb Raider","theme37-28":"Cult of the Lamb","theme37-29":"Cult of the Lamb","theme37-30":"Cult of the Lamb","theme37-31":"Silent Hill","theme37-32":"Silent Hill","theme37-33":"Silent Hill","theme37-34":"The Elder Scrolls","theme37-35":"The Elder Scrolls","theme37-36":"The Elder Scrolls","theme37-37":"Metroid","theme37-38":"Metroid","theme37-39":"Metroid","theme37-40":"Super Mario","theme37-41":"Super Mario","theme37-42":"Super Mario","theme37-43":"The Legend of Zelda","theme37-44":"The Legend of Zelda","theme37-45":"The Legend of Zelda","theme37-46":"Grand Theft Auto","theme37-47":"Grand Theft Auto","theme37-48":"Grand Theft Auto","theme37-49":"Grand Theft Auto","theme37-50":"Need for Speed","theme37-51":"Need for Speed","theme37-52":"Need for Speed","theme37-53":"Xbox","theme37-54":"Studio Ghibli","theme37-55":"Studio Ghibli","theme37-56":"Studio Ghibli","theme37-57":"Studio Ghibli","theme37-58":"Studio Ghibli","theme37-59":"Studio Ghibli","theme37-60":"Studio Ghibli","theme37-61":"Studio Ghibli","theme37-62":"Studio Ghibli","theme37-63":"Studio Ghibli","theme37-64":"Studio Ghibli","theme37-65":"Studio Ghibli","theme37-66":"Studio Ghibli","theme37-67":"Studio Ghibli","theme37-68":"Studio Ghibli","theme37-69":"Studio Ghibli","theme37-70":"Studio Ghibli","theme37-71":"PlayStation","theme37-72":"PlayStation","theme37-73":"PlayStation","theme37-74":"Pokémon","theme37-75":"Pokémon","theme37-76":"Bloodborne","theme37-77":"Blade Runner","theme37-78":"Blade Runner","theme37-79":"Bloodborne","theme37-80":"Minecraft","theme38-202":"Cyberpunk","theme38-203":"God of War","theme38-204":"God of War","theme38-205":"God of War","theme38-206":"God of War","theme38-207":"Forza","theme38-208":"Forza","theme38-209":"Forza","theme38-210":"Forza","theme38-211":"Valheim","theme38-212":"Valheim","theme38-213":"Valheim","theme38-214":"Valheim","theme38-215":"Portal","theme38-216":"Portal","theme38-217":"Portal","theme38-218":"Portal","theme38-219":"The Witcher","theme38-220":"The Witcher","theme38-221":"The Witcher","theme38-222":"The Witcher","theme38-223":"Resident Evil","theme38-224":"Resident Evil","theme38-225":"Resident Evil","theme38-226":"Resident Evil","theme38-227":"Tomb Raider","theme38-228":"Tomb Raider","theme38-229":"Tomb Raider","theme38-230":"Tomb Raider","theme38-231":"Cult of the Lamb","theme38-232":"Cult of the Lamb","theme38-233":"Cult of the Lamb","theme38-234":"Cult of the Lamb","theme38-235":"Grand Theft Auto","theme38-236":"Grand Theft Auto","theme38-237":"Grand Theft Auto","theme38-238":"Halo","theme38-239":"Halo","theme38-240":"Halo","theme38-241":"Halo","theme38-242":"Need for Speed","theme38-243":"Need for Speed","theme38-244":"Need for Speed","theme38-245":"Need for Speed","theme38-246":"Minecraft","theme38-247":"Minecraft","theme38-248":"Minecraft","theme38-249":"Minecraft","theme38-250":"Minecraft","theme38-251":"Minecraft","theme38-252":"Xbox","theme38-253":"Xbox","theme38-254":"Xbox","theme38-255":"Xbox","theme38-256":"Xbox","theme38-257":"Xbox","theme38-258":"Silent Hill","theme38-259":"Silent Hill","theme38-260":"Silent Hill","theme38-261":"Silent Hill","theme38-262":"The Elder Scrolls","theme38-263":"The Elder Scrolls","theme38-264":"The Elder Scrolls","theme38-265":"The Elder Scrolls","theme38-266":"PlayStation","theme38-267":"PlayStation","theme38-268":"PlayStation","theme38-269":"Bloodborne","theme38-270":"Bloodborne","theme38-271":"Bloodborne","theme38-272":"Bloodborne","theme38-273":"Bloodborne","theme38-274":"Blade Runner","theme38-275":"Blade Runner","theme38-276":"Blade Runner","theme38-277":"Blade Runner","theme38-278":"Metroid","theme38-279":"Metroid","theme38-280":"Metroid","theme38-281":"Metroid","theme38-282":"Super Mario","theme38-283":"Super Mario","theme38-284":"Super Mario","theme38-285":"Super Mario","theme38-286":"Blade Runner","theme38-287":"PlayStation"};
modes.push(...morePalettes);
const WORK_GLYPHS=Object.freeze({
 server:['Server','M5 5h14v6H5zm0 8h14v6H5zM8 8h.01m0 8h.01m4-8h5m-5 8h5'],
 nas:['Storage / NAS','M5 4h14l2 10v5H3v-5zm-2 10h18m-10 2h6m-11 0h.01'],
 vm:['VM / hypervisor','M7 3h10v10H7zM3 14h8v7H3zm10 0h8v7h-8zM12 6v4m-2-2h4'],
 net:['Network','M9 3h6v5H9zM3 16h6v5H3zm12 0h6v5h-6zm-3-8v4m-6 4v-4h12v4'],
 dock:['Containers','M4 11h16l-2 7H6zm3-1V7h4v3m2 0V4h4v6M4 18l2 2h11l2-2'],
 stats:['Monitoring','M4 4v16h16M6 15l4-5 4 3 5-7'],
 ai:['AI / inference','M7 7h10v10H7zM9 3v4m6-4v4M9 17v4m6-4v4M3 9h4m-4 6h4m10-6h4m-4 6h4m-11-3h4'],
 term:['Terminal / remote','M3 5h18v14H3zm4 4 3 3-3 3m6 0h4'],
 media:['Media server','M4 5h16v14H4zm6 4v6l5-3z'],
 files:['Files / backup','M3 7h7l2 2h9l-2 10H3zM4 7V4h7l2 2h6v3'],
 router:['Router / firewall','M3 13h18v6H3zm4 0V5m10 8V5M6 16h.01m4 0h.01m4 0h3'],
 power:['UPS / power','M12 2 5 13h6l-1 9 9-12h-6z'],
 camera:['Camera','M3 8h4l2-3h6l2 3h4v11H3zm6 5a3 3 0 1 0 6 0 3 3 0 1 0-6 0z'],
 dns:['DNS / domains','M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18zM3 12h18M12 3c-4 4-4 14 0 18m0-18c4 4 4 14 0 18'],
 game:['Game server','M7 8h10c3 0 5 3 5 7s-3 3-5 1l-1-1H8l-1 1c-2 2-5 2-5-1s2-7 5-7zm1 1v5m-3-2h6m5-2h.01m3 2h.01']
});
const APP_GLYPHS=Object.freeze({
 netflix:'M7 20V4h3l7 16h-3L7 4m10 16V4',
 youtube:'M3 8c0-2 2-3 4-3h10c3 0 4 1 4 3v8c0 2-1 3-4 3H7c-2 0-4-1-4-3zm7 1 5 3-5 3z',
 prime:'M5 15q6 6 13 1m-3 0 4-1-.5 4M7 12V6h5a2 2 0 1 1 0 4H7',
 applemusic:'M10 7v10a2 2 0 1 1-2-2h2m0-8 8-2v10a2 2 0 1 1-2-2h2',
 pandora:'M7 19V5h7a4 4 0 0 1 0 8H7m2-6h4',
 max:'M4 18V6l4 6 4-6v12m2-9 6 7m0-7-6 7',
 disney:'M5 8q6-6 15-2M7 10v9h4c7 0 8-9 0-9z',
 hulu:'M5 17V6m0 6h4v5m4-6v6h4v-6m4-5v11',
 appletv:'M4 7h8m-4 0v11m7-6 2 6 4-6',
 channelsurfer:'M8 3l4 4 4-4M5 7h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2zm3 14h8M5 14c3 0 3-3 6-3s4 3 7 3m-13 2c3 0 3-3 6-3s4 3 7 3',
 xbox:'M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18zM6 7c5 2 9 6 11 10M18 7c-5 2-9 6-11 10',
 ps5:'M10 4v15m0-15c5 0 7 2 7 5s-2 4-4 2m-3 4-4 2q-2 2 3 2m4 0 6-2q3-2-2-2',
 steam:'M5 16l6 3 6-7m-3-5a4 4 0 1 0 8 0 4 4 0 1 0-8 0zm3 0h2M6 16a3 3 0 1 0 6 0 3 3 0 1 0-6 0z',
 moon:'M20 15a7.8 7.8 0 0 1-11-10A8.5 8.5 0 1 0 20 15z',
 retro:'M5 5h14v14H5zm3 4h8v5H8zm2 5v3m4-3v3',
 dolphin:'M3 16q4-2 5-5c4-5 9-5 13-2-4 0-5 3-7 5-3 3-6 2-8 4m2-7 3-4-1 6',
 ps2:'M4 7h16v10H4zm3 2v6m3-6v6m3-6v6m4-4h.01',
 psp:'M3 7h18v10H3zm5 2h8v6H8zm-3 3h.01m14 0h.01',
 flashpoint:'M13 3 5 13h6l-1 8 9-12h-6z',
 joto:'M4 7h16v10H4zm4 4h.01m4 0h.01m4 0h.01M9 20h6'
});
function smallGlyph(path){
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg'), p=document.createElementNS(svg.namespaceURI,'path');
 svg.setAttribute('viewBox','0 0 24 24'); svg.setAttribute('aria-hidden','true');svg.setAttribute('class','tileGlyph36');
 p.setAttribute('d',path);p.setAttribute('fill','none');p.setAttribute('stroke','currentColor');p.setAttribute('stroke-width','1.55');p.setAttribute('stroke-linecap','round');p.setAttribute('stroke-linejoin','round');svg.append(p);
 return svg;
}
window.ElysiumThemeCatalog=Object.freeze(Object.fromEntries(modes.map(([id,name])=>[id,name])));
const defaults={theme:'abyss',delay:5,mode:9,military:false,effects:'adaptive',library:false};
const pref=k=>profile.settings[k]??defaults[k];
const tab=id=>profile.tabs.find(x=>x.id===id), grids={watch:$('#tiles'),play:$('#games'),work:$('#adminTiles')}, keys={watch:$('#watch'),play:$('#play'),work:$('#admin')};
const glyphs={
 watch:'<path d="M4 5v14l10-7zM17 6v12m4-12v12"/>',play:'<path d="M7 8h10c3 0 5 3 5 7 0 2-2 3-4 1l-2-2H8l-2 2c-2 2-4 1-4-1 0-4 2-7 5-7zm0 1v4m-2-2h4m7 0h.01m3 1h.01"/>',
 admin:'<path d="M3 4h13v11H3zm3 15h7m-4-4v4m9-15h4v15h-4zm2 4h.01m0 4h.01m0 4h.01"/>',
 search:'<circle cx="10.5" cy="10.5" r="5.5"/><path d="m15 15 5 5"/>',
 web:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c4 4 4 14 0 18-4-4-4-14 0-18"/>',
 services:'<path d="m3 11 9-7 9 7m-2-1v10H5V10m5 10v-6h4v6"/>',
 idle:'<path d="M20 14A9 9 0 0 1 10 4a9 9 0 1 0 10 10Z"/>',theme:'<path d="M12 2a10 10 0 1 0 0 20q3 0 2-3t3-4q6 0 5-5A10 10 0 0 0 12 2M7 10h1m3-4h1m4 3h1"/>',
 connect:'<path d="M7 2h10q1 0 1 2v16q0 2-1 2H7q-1 0-1-2V4q0-2 1-2M11 18h2"/>',
 setup:'<path d="M3 7h5m4 0h9M3 17h10m4 0h4M8 4h4v6H8ZM13 14h4v6h-4Z"/>'
};
function icon(b,name){
 const t=document.createElement('template');
 t.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round">'+glyphs[name]+'</svg>';
 b.replaceChildren(t.content);
}
for(const id of ['watch','play','admin','idle','theme','connect','setup'])icon($('#'+id),id);
icon($('#find'),'search');
function store(next=profile){const valid=P.decode(next);localStorage.setItem(KEY,JSON.stringify(valid));profile=valid}
function markUsage(name){usage[name]=Math.min(999999,(Number(usage[name])||0)+1);try{localStorage.setItem(USE,JSON.stringify(usage))}catch{}}
function makeTile(data){
 const a=node('a',null,'tile26'+(data.builtin?' default26':''));a.href=data.url;a.title=data.name;a.setAttribute('aria-label',data.name);
 if(!data.url.startsWith('elysium:')){a.target='_blank';a.rel='noopener noreferrer'}
 a.style.setProperty('--tile',data.color||'#375572');
 const mark=node('span',data.icon||(data.kind==='node'?'◇':data.name.slice(0,2)));
 const workIcon=data.kind==='node' && (data.icon ? (data.icon.startsWith('@')?data.icon.slice(1):'') : 'server');
 if(data.optional){
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg'),glyph=document.createElementNS(ns,'path'),word=document.createElementNS(ns,'text');
  svg.setAttribute('viewBox','0 0 120 90');svg.setAttribute('aria-hidden','true');svg.style.cssText='width:86%;height:82%';
  glyph.setAttribute('d',data.glyph);glyph.setAttribute('transform','translate(43 2) scale(1.45)');glyph.setAttribute('stroke','#fff');glyph.setAttribute('stroke-width','1.65');glyph.setAttribute('stroke-linejoin','round');glyph.setAttribute('stroke-linecap','round');glyph.setAttribute('fill','none');
  word.setAttribute('x','60');word.setAttribute('y','69');word.setAttribute('text-anchor','middle');word.setAttribute('fill','#fff');word.setAttribute('font-size',data.icon.length>7?'17':data.icon.length>4?'21':'26');word.setAttribute('font-weight','700');word.textContent=data.icon;
  svg.append(glyph,word);mark.replaceChildren(svg);
 }else if(data.id==='flashpoint'){
  mark.dataset.playBrand='flashpoint';
  const img=node('img');img.src='icons/brands/flashpoint.svg';img.alt='';img.decoding='async';mark.replaceChildren(img);
 }else if(data.id==='peacock'){
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 120 50');svg.setAttribute('class','tileGlyph36');svg.setAttribute('aria-hidden','true');
  const word=document.createElementNS(svg.namespaceURI,'text');word.setAttribute('x','60');word.setAttribute('y','26');word.setAttribute('text-anchor','middle');word.setAttribute('fill','#fff');word.setAttribute('font-size','25');word.setAttribute('font-weight','750');word.textContent='peacock';svg.append(word);
  ['#f9d949','#f59b42','#f05756','#a971e2','#438deb','#43cc99'].forEach((color,i)=>{const c=document.createElementNS(svg.namespaceURI,'circle');c.setAttribute('cx',String(35+i*10));c.setAttribute('cy','37');c.setAttribute('r','3.4');c.setAttribute('fill',color);svg.append(c)});mark.replaceChildren(svg);
 }else {
  const id=({yt:'youtube',music:'applemusic',apple:'appletv',hbo:'max'})[data.id]||data.id;
  const path=id&&Object.hasOwn(APP_GLYPHS,id)?APP_GLYPHS[id]:(workIcon&&Object.hasOwn(WORK_GLYPHS,workIcon)?WORK_GLYPHS[workIcon][1]:null);
  if(path)mark.replaceChildren(smallGlyph(path));
 }
 mark.setAttribute('aria-hidden','true');
 a.append(mark,node('span',data.name,'title26'));
 a.addEventListener('click',()=>markUsage(data.name));a.addEventListener('auxclick',e=>{if(e.button===1)markUsage(data.name)});
 return a;
}
// Retain an unchanged first-page catalog instead of rebuilding every SVG,
 // anchor and handler on repeated tab visits. Usage sorting and profile
 // edits are still evaluated; a later page keeps the original reset-to-first
 // behavior, and externally replaced nodes invalidate the cache.
const rendered=new Map();
function render(id){
 const seed=(P.BUILTIN[id]||[]).map(([id,name,url,icon,color])=>({id,name,url,icon,color,builtin:true}));
 if(id==='watch')for(const [id,name,,,url,color,icon,glyph] of window.ElysiumWatchSearch?.enabledExtras()||[])if(!tab('watch').shortcuts.some(x=>x.url===url&&!x.hidden))seed.push({id,name,url,color,icon,glyph,builtin:true,optional:true});
 const extras=[...tab(id).shortcuts];
 if(id==='work')for(const [name,url] of Object.entries(tab(id).slots||{}))if(url&&!extras.some(x=>x.name===name&&x.url===url))extras.push({name,url,kind:'node'});
 const items=[...seed,...extras.filter(x=>!x.hidden)];
 const sorted=items.map((x,i)=>[x,i]).sort((a,b)=>(Number(usage[b[0].name])||0)-(Number(usage[a[0].name])||0)||a[1]-b[1]);
 if(id==='watch'&&(!document.body.dataset.elysiumLayout||document.body.dataset.elysiumLayout==='tablet')){
  const at=sorted.findIndex(([x])=>x.builtin&&x.id==='peacock');if(at>=0)sorted.splice(Math.min(10,sorted.length-1),0,sorted.splice(at,1)[0]);
 }
 const grid=grids[id],signature=JSON.stringify(sorted.map(([x])=>x)),cached=rendered.get(id);
 if(cached?.signature===signature&&Number(grid.dataset.elyPage||1)===1&&grid.children.length===cached.nodes.length&&cached.nodes.every((n,i)=>grid.children[i]===n))return;
 grid.replaceChildren(...sorted.map(([x])=>makeTile(x)));
 if(!items.length){const empty=btn('Add a Work shortcut',()=>openSettings('work'));empty.classList.add('empty26');grid.append(empty)}
 rendered.set(id,{signature,nodes:[...grid.children]});
}
function switchTab(id){
 if(id==='work'&&!tab('work').enabled)id='watch';
 active=id;keys.work.hidden=!tab('work').enabled;
 for(const k of Object.keys(keys))keys[k].setAttribute('aria-pressed',String(id===k));
 grids.watch.hidden=id!=='watch';grids.play.hidden=id!=='play';$('#adminView').hidden=id!=='work';$('#search').hidden=id!=='watch';
 render(id);document.dispatchEvent(new Event('elysium:view'));
}
for(const id of Object.keys(keys)){keys[id].onclick=()=>switchTab(id);ElysiumTileFit(grids[id],id)}
function setTheme(){
 const theme=modes.some(x=>x[0]===pref('theme'))?pref('theme'):'abyss';
 const extra=morePalettes.find(x=>x[0]===theme),style=document.body.style;
 for(const [i,key] of ['--left','--right','--ice'].entries()){
  if(extra)style.setProperty(key,extra[i+2]);else style.removeProperty(key);
 }
 document.body.dataset.theme=theme;
}
document.addEventListener("elysium:set-theme",e=>{if(modes.some(x=>x[0]===e.detail)){profile.settings.theme=e.detail;store();setTheme()}});
function setScope(){const b=$('#scope'),on=pref('library');b.setAttribute('aria-label','Search scope: '+(on?'Our services':'Open web'));b.title=b.getAttribute('aria-label');b.setAttribute('aria-pressed',String(on));icon(b,on?'services':'web')}
$('#scope').onclick=()=>{profile.settings.library=!pref('library');store();setScope()};
$('#search').onsubmit=e=>{
 e.preventDefault();
 const title=$('#term').value.trim().replaceAll('"','');
 if(!title)return;
 const css=getComputedStyle(document.body),p=new URLSearchParams({title,skin:document.body.dataset.theme});
 for(const k of ['base','left','right','ice'])p.set(k,css.getPropertyValue('--'+k).trim());
 if(pref('library')){
  const url=window.ElysiumWatchSearch?.url(title,'#'+p);
  if(!url){const t=$('#term');t.setCustomValidity('Enable at least one streaming service in Settings, or switch to Open web.');t.reportValidity();setTimeout(()=>t.setCustomValidity(''),0);return}
  window.open(url,'_blank','noopener,noreferrer');return
 }
 const query=new URLSearchParams({text:title+' watch online',elysium:'results',et:title});
 window.open('https://yandex.com/search/?'+query+'#'+p,'_blank','noopener,noreferrer');
};
const settings=$('#settings'), content=$('#settingsContent');
let editing='work';
const label=(caption,el)=>{const l=node('label');l.append(el,document.createTextNode(' '+caption));return l};
const wizard=node('dialog');wizard.id='workWizard36';wizard.setAttribute('aria-labelledby','workWizardTitle36');document.body.append(wizard);
const labels36={
 server:'Home server',nas:'NAS',vm:'Hypervisor',net:'Network dashboard',dock:'Containers',stats:'Uptime monitor',
 ai:'Local AI console',term:'Remote desktop',media:'Media server',files:'File browser',router:'Router console',
 power:'Power monitoring',camera:'Cameras',dns:'DNS dashboard',game:'Game server'
};
function openWorkWizard(){
 let step=1,selected=new Set(),draft=Object.create(null),saved=false;
 settings.close();
 function draw(){
  const header=node('header'),title=node('h2','Work setup');title.id='workWizardTitle36';title.tabIndex=-1;
  header.append(title,btn('Cancel',()=>wizard.close()));
  const progress=node('p',['1 / 3 · Choose services','2 / 3 · Enter shortcuts','3 / 3 · Review and add'][step-1],'wizardStep36');
  const info=node('p',step===1?'Pick what you want on your Work tab. Nothing is added until you finish.':
   step===2?'Paste an HTTP or HTTPS dashboard address for each tile. Elysium stores links locally; it doesn’t scan your network or sign in.':
   'These tiles will be added to your Work tab. Existing tiles and settings stay as they are.');
  const status=node('p',null,'status26');status.setAttribute('role','status');
  const form=node('form',null,'wizardForm36'),body=node('div',null,'wizardBody36'), actions=node('div',null,'actions26');
  function duplicate(items){return new Set(items.map(x=>x.url)).size<items.length}
  function clean(){return [...selected].map(id=>({name:draft[id].name.trim(),url:P.url(draft[id].url),icon:'@'+id,kind:'node'}))}
  if(step===1){
   const choices=node('div',null,'wizardChoices36');
   for(const [id,[caption,path]] of Object.entries(WORK_GLYPHS)){
    const b=btn(caption,()=>{if(selected.has(id))selected.delete(id);else selected.add(id);b.setAttribute('aria-pressed',String(selected.has(id)));next.disabled=!selected.size});
    b.prepend(smallGlyph(path));b.setAttribute('aria-pressed',String(selected.has(id)));choices.append(b);
   }
   body.append(choices);
  }else if(step===2){
   for(const id of selected){
    const x=draft[id] ||= {name:labels36[id],url:''},group=node('fieldset',null,'wizardCard36');
    const legend=node('legend',WORK_GLYPHS[id][0]);legend.prepend(smallGlyph(WORK_GLYPHS[id][1]));
    const name=node('input'),url=node('input');name.value=x.name;name.required=true;name.maxLength=60;name.setAttribute('aria-label',WORK_GLYPHS[id][0]+' name');
    url.value=x.url;url.required=true;url.type='url';url.placeholder='https://';url.maxLength=1600;url.setAttribute('aria-label',WORK_GLYPHS[id][0]+' URL');
    name.oninput=()=>{x.name=name.value};url.oninput=()=>{x.url=url.value;url.setCustomValidity('')};
    const l1=node('label','Tile name'),l2=node('label','Service URL');l1.append(name);l2.append(url);group.append(legend,l1,l2);body.append(group);
   }
  }else{
   const list=node('ul',null,'wizardReview36');
   for(const item of clean()){
    const li=node('li');li.append(smallGlyph(WORK_GLYPHS[item.icon.slice(1)][1]),node('strong',item.name),node('small',new URL(item.url).host));list.append(li);
   }
   body.append(list);
  }
  if(step>1)actions.append(btn('Back',()=>{step--;draw()}));
  const next=node('button',step===3?'Add to Work':'Continue');next.type='submit';next.disabled=step===1&&!selected.size;actions.append(next);
  form.onsubmit=e=>{
   e.preventDefault();
   if(step===2){
    const items=clean();
    if(items.some(x=>!x.name||!x.url)){status.textContent='Use a short name and a valid HTTP(S) URL without credentials.';return}
    if(duplicate(items)){status.textContent='Each tile needs a different address.';return}
   }
   if(step<3){step++;draw();return}
   try{
    const next=structuredClone(profile),t=next.tabs.find(x=>x.id==='work');
    const oldUrls=new Set([...t.shortcuts.map(x=>x.url),...Object.values(t.slots||{})]);
    const fresh=clean().filter(x=>!oldUrls.has(x.url));
    if(!fresh.length){status.textContent='These addresses are already on your Work tab. No duplicates added.';return}
    t.shortcuts.push(...fresh);t.enabled=true;store(next);saved=true;wizard.close();switchTab('work');
    keys.work.focus({preventScroll:true});
   }catch(err){status.textContent=err.message}
  };
  form.append(body,actions);wizard.replaceChildren(header,progress,info,form,status);
  title.focus({preventScroll:true});
 }
 wizard.addEventListener('close',()=>{if(!saved){openSettings('work');document.getElementById('workWizardLaunch36')?.focus()}},{once:true});
 wizard.showModal();draw();
}
function openSettings(id='work'){
 editing=id;content.replaceChildren();
 const status=node('p',null,'status26');status.setAttribute('role','status');
 const enabled=node('input');enabled.type='checkbox';enabled.checked=tab('work').enabled;
 enabled.onchange=()=>{tab('work').enabled=enabled.checked;store();switchTab(active);status.textContent=enabled.checked?'Work enabled.':'Work hidden.'};
 const opts=node('div',null,'panel26');
 const delay=node('input');delay.type='number';delay.min='1';delay.max='180';delay.value=pref('delay');
 delay.setAttribute('aria-label','Idle delay in minutes');delay.onchange=()=>{if(delay.reportValidity()){profile.settings.delay=Number(delay.value);store();scheduleIdle(true)}};
 const clock=node('input');clock.type='checkbox';clock.checked=pref('military');clock.onchange=()=>{profile.settings.military=clock.checked;store();setClock()};
 const effects=node('select');effects.setAttribute('aria-label','Motion quality');
 for(const [value,title] of [['adaptive','Adaptive'],['low','Low motion'],['balanced','Full motion'],['still','Still']])effects.add(new Option(title,value));
 effects.value=Array.from(effects.options).some(o=>o.value===pref('effects'))?pref('effects'):'adaptive';
 effects.onchange=()=>{profile.settings.effects=effects.value;store()};
 opts.append(label('Enable Work',enabled),label('Idle delay (min)',delay),label('24-hour time',clock),label('Motion quality',effects));
 const chooser=node('select');chooser.setAttribute('aria-label','Tab to edit');
 for(const t of profile.tabs)chooser.add(new Option(t.label,t.id));
 chooser.value=editing;chooser.onchange=()=>openSettings(chooser.value);
 const rows=node('ul');
 for(const [i,item] of tab(editing).shortcuts.entries()){
  const li=node('li');li.append(node('span',item.name),btn('Remove',()=>{tab(editing).shortcuts.splice(i,1);store();switchTab(active);openSettings(editing)}));rows.append(li);
 }
 if(editing==='work')for(const [name,url] of Object.entries(tab('work').slots||{})){
  const li=node('li');li.append(node('span',name+(url?'':' · No address')),btn('Remove',()=>{delete tab('work').slots[name];store();switchTab(active);openSettings(editing)}));rows.append(li);
 }
 const form=node('form'),name=node('input'),address=node('input'),mark=node('input'),add=node('button','Add shortcut');
 name.required=true;name.maxLength=60;name.placeholder='Shortcut name';name.setAttribute('aria-label','Shortcut name');
 address.required=true;address.type='url';address.placeholder='https://…';address.setAttribute('aria-label','Shortcut URL');
 mark.maxLength=7;mark.placeholder='Icon (optional)';mark.setAttribute('aria-label','Shortcut icon');
 form.append(name,address,mark,add);
 form.onsubmit=e=>{
  e.preventDefault();
  const url=P.url(address.value);if(!url){status.textContent='Use an HTTP(S) address without credentials.';return}
  try{
   const next=structuredClone(profile),t=next.tabs.find(x=>x.id===editing);
   t.shortcuts.push({name:name.value,url,icon:mark.value,kind:editing==='work'?'node':'link'});
   t.enabled=true;store(next);switchTab(active);openSettings(editing);
  }catch(ex){status.textContent=ex.message}
 };
 const actions=node('div',null,'actions26'),file=node('input');file.type='file';file.accept='.json,application/json';file.hidden=true;
 file.onchange=async()=>{
  try{
   const selection=file.files[0];if(!selection)return;
   if(selection.size>P.MAX_BYTES)throw Error('This backup is too large.');
   const incoming=P.parse(await selection.text());const list=incoming.tabs.map(x=>x.label).join(', ');
   if(!confirm('Replace the saved shortcuts for '+list+'? Other tabs are kept.'))return;
   store(P.merge(profile,incoming));setTheme();setScope();switchTab(active);openSettings(editing);
   $('#settingsContent .status26').textContent='Restored '+list+'.';
  }catch(ex){status.textContent='Import stopped: '+ex.message}
  finally{file.value=''}
 };
 actions.append(btn('Export all tabs',()=>P.download(profile)),btn('Export this tab',()=>P.download(profile,editing)),btn('Import backup',()=>file.click()),file);
 const wizardStart=btn('Set up Work tab',openWorkWizard);wizardStart.id='workWizardLaunch36';
 content.append(opts,chooser,wizardStart);
 content.append(form,rows,actions,node('p','Backups can contain private shortcut addresses. They do not include browser history or passwords.'),status);
 if(!settings.open)settings.showModal();
}
$('#setup').onclick=()=>openSettings(active==='work'?'work':active);
for(const b of document.querySelectorAll('[data-close]'))b.onclick=()=>b.closest('dialog').close();
$('#theme').onclick=()=>{
 const panel=$('#palettes');
 const picker=$('#picker');
 let search=picker.querySelector('#paletteSearch'),group=picker.querySelector('#paletteFranchise');
 if(!search){
  search=node('input');search.id='paletteSearch';search.type='search';search.placeholder='Find a palette';
  search.setAttribute('aria-label','Find a palette');
  group=node('select');group.id='paletteFranchise';group.setAttribute('aria-label','Franchise');
  group.add(new Option('All themes',''));group.add(new Option('Original color palettes','base'));
  for(const n of [...new Set(Object.values(franchiseModes))].sort())group.add(new Option(n,n));
  panel.before(group,search);
 }
 function drawPalettes(){
 const q=search.value.trim().normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase();
 const matches=modes.filter(([id,name])=>(!group.value||(group.value==='base'?!franchiseModes[id]:franchiseModes[id]===group.value))&&name.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase().includes(q));
 if(!matches.length){panel.replaceChildren(node('p','No matching palettes.'));return;}
 panel.replaceChildren(...matches.map(([id,name,...colors])=>{
  const b=btn(name,()=>{profile.settings.theme=id;store();setTheme();$('#picker').close()});
  b.setAttribute('aria-pressed',String(document.body.dataset.theme===id));
  const swatch=node('i');swatch.style.background='linear-gradient(90deg,'+colors.map((x,i)=>x+' '+(i*33.333)+'% '+((i+1)*33.333)+'%').join(',')+')';
  b.append(swatch);return b;
 }));
 }
 search.oninput=drawPalettes;group.onchange=drawPalettes;search.value='';group.value=franchiseModes[document.body.dataset.theme]||'';drawPalettes();
 picker.showModal();
};
$('#connect').onclick=()=>{
 const links=P.BUILTIN.watch.map(([,name,url])=>{const a=node('a',name);a.href=url;a.target='_blank';a.rel='noopener noreferrer';return a});
 $('#providerLinks').replaceChildren(...links);$('#connectPanel').showModal();
};
const overlay=$('#idleOverlay'),canvas=$('#city');
let ctx,idlePalette,idleTones;
function drawCity(){
 clearTimeout(drawTimer);
 if(overlay.hidden||document.hidden||(window.ElysiumIdleStudio&&window.ElysiumIdleStudio.mode()!=='haunt'))return;
 const requested=pref('effects'),budget=ElysiumGlance.motionBudget,sample=budget?.start('public-city',media.matches?'still':requested);
 const mode=sample?.tier||requested,cap=mode==='balanced'?640:(mode==='low'?480:576);
 const w=Math.min(cap,innerWidth),h=Math.max(1,Math.round(Math.min(550,w*innerHeight/innerWidth)*.76));
 if(canvas.width!==w||canvas.height!==h){canvas.width=w;canvas.height=h}
 ctx ||= canvas.getContext('2d');
 if(!ctx)return;
 const still=media.matches||mode==='still',age=still?0:(performance.now()-idleStarted)/1000;
 const palette=idlePalette||(idlePalette=ElysiumGlance.colors()),layers=ElysiumGlance.getLayers(palette,drawCity);
 ctx.imageSmoothingEnabled=false;ctx.clearRect(0,0,w,h);
 for(const [i,c] of layers.entries()){
  const width=Math.round(w*(innerWidth<650?18:12.6)),height=Math.floor(h*(i?1:.74));
  const offset=Math.floor(age*width/(i?618:876))%width;
  for(let x=0,s=offset;x<w;s=0){const span=Math.min(width-s,w-x);ctx.drawImage(c,s*c.width/width,0,span*c.width/width,c.height,x,h-height-(i?0:h*.24),span,height);x+=span}
 }
 const tones=idleTones||(idleTones=ElysiumGlance.actors(palette));
 for(let i=0;i<14;i++){
  const x=Math.floor(((w*(i+.3)/14+age*(i%2?1.8:-1.3))%w+w)%w),y=Math.floor(h*(.634+(i%3)*.018));
  const stride=Math.floor(age*2+i)%2;
  ctx.fillStyle=tones.shadow;ctx.fillRect(x-1,y+4,6,1);
  ctx.fillStyle=tones.souls[i%tones.souls.length];ctx.fillRect(x,y-2,2,2);ctx.fillRect(x-1,y,4,3);ctx.fillRect(x+stride,y+3,2,1);
 }

 for(let i=0;i<6;i++){
  const x=Math.floor((w*(i+.4)/6+age*(3+i*.3))%w),y=Math.floor(h*(.76+i*.038));
  ctx.fillStyle=tones.hull;ctx.fillRect(x,y,14,3);ctx.fillStyle=tones.rim;ctx.fillRect(x,y,14,1);
  ctx.fillStyle=tones.shadow;ctx.fillRect(x+4,y-6,3,6);ctx.fillStyle=tones.lantern;ctx.fillRect(x+8,y-2,2,2);
 }
 if(!still){const delay=mode==='low'?250:166;if(sample)budget.finish(sample,delay);drawTimer=setTimeout(drawCity,delay)}
}
function setClock(){
 const now=new Date(),text=now.toLocaleTimeString([], {hour:'numeric',minute:'2-digit',hour12:!pref('military')});
 $('#topClock').textContent=text;$('#idleClock').textContent='⌛ '+text;
}
function runClock(){clearTimeout(clockTimer);if(document.hidden)return;setClock();clockTimer=setTimeout(runClock,60030-Date.now()%60000)}
function startIdle(){document.body.dataset.effects=pref('effects');if(document.hidden||document.querySelector('dialog[open]'))return;clearTimeout(idleTime);idleTime=0;overlay.hidden=false;main.inert=true;idleStarted=performance.now();idlePalette=idleTones=null;setClock();drawCity()}
function wake(){if(overlay.hidden)return;overlay.hidden=true;main.inert=false;clearTimeout(drawTimer);ElysiumGlance.motionBudget?.reset('public-city');canvas.width=canvas.height=1;$('#idle').focus({preventScroll:true});scheduleIdle()}
function idleCheck(){
 idleTime=0;
 if(!overlay.hidden||document.hidden)return;
 const remaining=idleDue-performance.now();
 if(remaining>0){idleTime=setTimeout(idleCheck,Math.ceil(remaining));return}
 startIdle();
}
function scheduleIdle(reset=false){
 if(reset===true){clearTimeout(idleTime);idleTime=0}
 if(!overlay.hidden||document.hidden)return;
 const delay=(Number(pref('delay'))||5)*60000;
 idleDue=performance.now()+delay;
 if(!idleTime)idleTime=setTimeout(idleCheck,delay);
}
$('#idle').onclick=startIdle;$('#wake').onclick=wake;
addEventListener('resize',drawCity,{passive:true});media.addEventListener('change',drawCity);
document.addEventListener('visibilitychange',()=>{
 if(document.hidden){clearTimeout(drawTimer);ElysiumGlance.motionBudget?.reset('public-city');clearTimeout(idleTime);idleTime=0;clearTimeout(clockTimer);return}
 runClock();drawCity();scheduleIdle();
});
for(const dialog of document.querySelectorAll('dialog'))dialog.addEventListener('close',scheduleIdle);
for(const ev of ['pointerdown','pointermove','wheel','keydown'])document.addEventListener(ev,scheduleIdle,{passive:true});
function move(dx,dy){
 if(window.ElysiumLayoutNav?.move(dx<0?'Left':dx>0?'Right':dy<0?'Up':'Down'))return;
 if(dx&&window.ElysiumTabletPages?.move(dx))return;
 const start=document.activeElement;if(!start||start===document.body){keys[active]?.focus();return}
 const area=document.querySelector('dialog[open]')||main,l=start.getBoundingClientRect();let best,score=Infinity;
 for(const e of area.querySelectorAll('a[href],button,input,select,summary')){
  if(e===start||e.disabled||!e.getClientRects().length||e.tabIndex<0||e.closest('[inert]'))continue;
  const r=e.getBoundingClientRect(),x=r.x+r.width/2-l.x-l.width/2,y=r.y+r.height/2-l.y-l.height/2;
  const along=x*dx+y*dy,across=Math.abs(dx?y:x);if(along<=3)continue;
  const s=along+across*3.3+(dx&&across>Math.max(l.height,r.height)*.64?400:0);
  if(s<score){best=e;score=s}
 }
 best?.focus();
}
const directions={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};
document.addEventListener('keydown',e=>{
 if(!overlay.hidden){e.preventDefault();wake();return}
 if(directions[e.key]&&!e.target.matches?.('input,select,textarea')){e.preventDefault();move(...directions[e.key])}
});
document.addEventListener('elysium:watch-catalog',()=>render('watch'));
switchTab('watch');setScope();setTheme();runClock();scheduleIdle();
})();
