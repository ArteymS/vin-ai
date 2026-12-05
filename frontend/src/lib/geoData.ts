export interface CityMeta {
  rank: number;
  slug: string;
  name: string;
  inCity: string;
  yandexRegionId: number;
  priorityTier: 1 | 2 | 3;
  wordstatMonthlyDemand: number;
  truckDemand: number;
  contractDemand: number;
  affinityIndex: number;
  hubNote: string;
}

export const CITIES: CityMeta[] = [
  { rank: 1, slug: "moskva", name: "Москва", inCity: "в Москве", yandexRegionId: 213, priorityTier: 1, wordstatMonthlyDemand: 6585, truckDemand: 1313, contractDemand: 602, affinityIndex: 91.1, hubNote: "Tier 1 · Москва и область · Affinity 91.1%" },
  { rank: 2, slug: "spb", name: "Санкт-Петербург", inCity: "в Санкт-Петербурге", yandexRegionId: 2, priorityTier: 1, wordstatMonthlyDemand: 2445, truckDemand: 715, contractDemand: 228, affinityIndex: 74.0, hubNote: "Tier 1 · Санкт-Петербург и Ленинградская область · Affinity 74.0%" },
  { rank: 3, slug: "novosibirsk", name: "Новосибирск", inCity: "в Новосибирске", yandexRegionId: 65, priorityTier: 1, wordstatMonthlyDemand: 2211, truckDemand: 269, contractDemand: 1401, affinityIndex: 70.0, hubNote: "Tier 1 · Новосибирская область · Affinity 70.0%" },
  { rank: 4, slug: "krasnoyarsk", name: "Красноярск", inCity: "в Красноярске", yandexRegionId: 62, priorityTier: 1, wordstatMonthlyDemand: 1412, truckDemand: 183, contractDemand: 900, affinityIndex: 78.3, hubNote: "Tier 1 · Красноярский край · Affinity 78.3%" },
  { rank: 5, slug: "ekaterinburg", name: "Екатеринбург", inCity: "в Екатеринбурге", yandexRegionId: 54, priorityTier: 1, wordstatMonthlyDemand: 1320, truckDemand: 418, contractDemand: 176, affinityIndex: 108.5, hubNote: "Tier 1 · Свердловская область · Affinity 108.5%" },
  { rank: 6, slug: "nizhny-novgorod", name: "Нижний Новгород", inCity: "в Нижнем Новгороде", yandexRegionId: 47, priorityTier: 1, wordstatMonthlyDemand: 1036, truckDemand: 207, contractDemand: 87, affinityIndex: 99.8, hubNote: "Tier 1 · Нижегородская область · Affinity 99.8%" },
  { rank: 7, slug: "krasnodar", name: "Краснодар", inCity: "в Краснодаре", yandexRegionId: 35, priorityTier: 1, wordstatMonthlyDemand: 1001, truckDemand: 317, contractDemand: 128, affinityIndex: 118.1, hubNote: "Tier 1 · Краснодарский край · Affinity 118.1%" },
  { rank: 8, slug: "rostov-na-donu", name: "Ростов-на-Дону", inCity: "в Ростове-на-Дону", yandexRegionId: 39, priorityTier: 1, wordstatMonthlyDemand: 888, truckDemand: 251, contractDemand: 94, affinityIndex: 111.0, hubNote: "Tier 1 · Ростовская область · Affinity 111.0%" },
  { rank: 9, slug: "chelyabinsk", name: "Челябинск", inCity: "в Челябинске", yandexRegionId: 56, priorityTier: 1, wordstatMonthlyDemand: 741, truckDemand: 236, contractDemand: 111, affinityIndex: 81.9, hubNote: "Tier 1 · Челябинская область · Affinity 81.9%" },
  { rank: 10, slug: "omsk", name: "Омск", inCity: "в Омске", yandexRegionId: 66, priorityTier: 1, wordstatMonthlyDemand: 741, truckDemand: 97, contractDemand: 344, affinityIndex: 58.4, hubNote: "Tier 1 · Омская область · Affinity 58.4%" },
  { rank: 11, slug: "kazan", name: "Казань", inCity: "в Казани", yandexRegionId: 43, priorityTier: 1, wordstatMonthlyDemand: 664, truckDemand: 251, contractDemand: 48, affinityIndex: 101.5, hubNote: "Tier 1 · Республика Татарстан · Affinity 101.5%" },
  { rank: 12, slug: "ufa", name: "Уфа", inCity: "в Уфе", yandexRegionId: 172, priorityTier: 1, wordstatMonthlyDemand: 664, truckDemand: 178, contractDemand: 71, affinityIndex: 87.7, hubNote: "Tier 1 · Республика Башкортостан · Affinity 87.7%" },
  { rank: 13, slug: "voronezh", name: "Воронеж", inCity: "в Воронеже", yandexRegionId: 193, priorityTier: 1, wordstatMonthlyDemand: 648, truckDemand: 185, contractDemand: 53, affinityIndex: 118.3, hubNote: "Tier 1 · Воронежская область · Affinity 118.3%" },
  { rank: 14, slug: "samara", name: "Самара", inCity: "в Самаре", yandexRegionId: 51, priorityTier: 1, wordstatMonthlyDemand: 587, truckDemand: 145, contractDemand: 57, affinityIndex: 114.4, hubNote: "Tier 1 · Самарская область · Affinity 114.4%" },
  { rank: 15, slug: "barnaul", name: "Барнаул", inCity: "в Барнауле", yandexRegionId: 197, priorityTier: 1, wordstatMonthlyDemand: 568, truckDemand: 140, contractDemand: 205, affinityIndex: 96.6, hubNote: "Tier 1 · Алтайский край · Affinity 96.6%" },
  { rank: 16, slug: "vladivostok", name: "Владивосток", inCity: "во Владивостоке", yandexRegionId: 75, priorityTier: 2, wordstatMonthlyDemand: 555, truckDemand: 119, contractDemand: 233, affinityIndex: 80.1, hubNote: "Tier 2 · Приморский край · Affinity 80.1%" },
  { rank: 17, slug: "volgograd", name: "Волгоград", inCity: "в Волгограде", yandexRegionId: 38, priorityTier: 2, wordstatMonthlyDemand: 546, truckDemand: 146, contractDemand: 50, affinityIndex: 97.1, hubNote: "Tier 2 · Волгоградская область · Affinity 97.1%" },
  { rank: 18, slug: "tyumen", name: "Тюмень", inCity: "в Тюмени", yandexRegionId: 55, priorityTier: 2, wordstatMonthlyDemand: 534, truckDemand: 141, contractDemand: 88, affinityIndex: 131.7, hubNote: "Tier 2 · Тюменская область · Affinity 131.7%" },
  { rank: 19, slug: "irkutsk", name: "Иркутск", inCity: "в Иркутске", yandexRegionId: 63, priorityTier: 2, wordstatMonthlyDemand: 515, truckDemand: 170, contractDemand: 167, affinityIndex: 82.4, hubNote: "Tier 2 · Иркутская область · Affinity 82.4%" },
  { rank: 20, slug: "tula", name: "Тула", inCity: "в Туле", yandexRegionId: 15, priorityTier: 2, wordstatMonthlyDemand: 480, truckDemand: 166, contractDemand: 20, affinityIndex: 99.7, hubNote: "Tier 2 · Тульская область · Affinity 99.7%" },
  { rank: 21, slug: "saratov", name: "Саратов", inCity: "в Саратове", yandexRegionId: 194, priorityTier: 2, wordstatMonthlyDemand: 452, truckDemand: 160, contractDemand: 41, affinityIndex: 83.3, hubNote: "Tier 2 · Саратовская область · Affinity 83.3%" },
  { rank: 22, slug: "khabarovsk", name: "Хабаровск", inCity: "в Хабаровске", yandexRegionId: 76, priorityTier: 2, wordstatMonthlyDemand: 428, truckDemand: 97, contractDemand: 194, affinityIndex: 68.7, hubNote: "Tier 2 · Хабаровский край · Affinity 68.7%" },
  { rank: 23, slug: "ryazan", name: "Рязань", inCity: "в Рязани", yandexRegionId: 11, priorityTier: 2, wordstatMonthlyDemand: 411, truckDemand: 119, contractDemand: 29, affinityIndex: 124.6, hubNote: "Tier 2 · Рязанская область · Affinity 124.6%" },
  { rank: 24, slug: "perm", name: "Пермь", inCity: "в Перми", yandexRegionId: 50, priorityTier: 2, wordstatMonthlyDemand: 392, truckDemand: 118, contractDemand: 62, affinityIndex: 60.6, hubNote: "Tier 2 · Пермский край · Affinity 60.6%" },
  { rank: 25, slug: "tolyatti", name: "Тольятти", inCity: "в Тольятти", yandexRegionId: 240, priorityTier: 2, wordstatMonthlyDemand: 380, truckDemand: 95, contractDemand: 16, affinityIndex: 271.4, hubNote: "Tier 2 · Самарская область · Affinity 271.4%" },
  { rank: 26, slug: "izhevsk", name: "Ижевск", inCity: "в Ижевске", yandexRegionId: 44, priorityTier: 2, wordstatMonthlyDemand: 375, truckDemand: 104, contractDemand: 32, affinityIndex: 85.5, hubNote: "Tier 2 · Удмуртская Республика · Affinity 85.5%" },
  { rank: 27, slug: "yaroslavl", name: "Ярославль", inCity: "в Ярославли", yandexRegionId: 16, priorityTier: 2, wordstatMonthlyDemand: 372, truckDemand: 148, contractDemand: 17, affinityIndex: 169.8, hubNote: "Tier 2 · Ярославская область · Affinity 169.8%" },
  { rank: 28, slug: "tver", name: "Тверь", inCity: "в Твери", yandexRegionId: 14, priorityTier: 2, wordstatMonthlyDemand: 362, truckDemand: 122, contractDemand: 38, affinityIndex: 121.4, hubNote: "Tier 2 · Тверская область · Affinity 121.4%" },
  { rank: 29, slug: "kirov", name: "Киров", inCity: "в Кирове", yandexRegionId: 46, priorityTier: 2, wordstatMonthlyDemand: 354, truckDemand: 118, contractDemand: 22, affinityIndex: 84.0, hubNote: "Tier 2 · Кировская область · Affinity 84.0%" },
  { rank: 30, slug: "ulyanovsk", name: "Ульяновск", inCity: "в Ульяновске", yandexRegionId: 195, priorityTier: 2, wordstatMonthlyDemand: 347, truckDemand: 86, contractDemand: 27, affinityIndex: 88.1, hubNote: "Tier 2 · Ульяновская область · Affinity 88.1%" },
  { rank: 31, slug: "lipetsk", name: "Липецк", inCity: "в Липецке", yandexRegionId: 9, priorityTier: 2, wordstatMonthlyDemand: 337, truckDemand: 148, contractDemand: 19, affinityIndex: 114.1, hubNote: "Tier 2 · Липецкая область · Affinity 114.1%" },
  { rank: 32, slug: "naberezhnye-chelny", name: "Набережные Челны", inCity: "в Набережных Челнах", yandexRegionId: 236, priorityTier: 2, wordstatMonthlyDemand: 329, truckDemand: 187, contractDemand: 8, affinityIndex: 184.9, hubNote: "Tier 2 · Республика Татарстан · Affinity 184.9%" },
  { rank: 33, slug: "vologda", name: "Вологда", inCity: "в Вологде", yandexRegionId: 21, priorityTier: 2, wordstatMonthlyDemand: 329, truckDemand: 126, contractDemand: 31, affinityIndex: 98.3, hubNote: "Tier 2 · Вологодская область · Affinity 98.3%" },
  { rank: 34, slug: "kaluga", name: "Калуга", inCity: "в Калуге", yandexRegionId: 6, priorityTier: 2, wordstatMonthlyDemand: 326, truckDemand: 107, contractDemand: 17, affinityIndex: 122.4, hubNote: "Tier 2 · Калужская область · Affinity 122.4%" },
  { rank: 35, slug: "penza", name: "Пенза", inCity: "в Пензе", yandexRegionId: 49, priorityTier: 2, wordstatMonthlyDemand: 322, truckDemand: 91, contractDemand: 47, affinityIndex: 75.8, hubNote: "Tier 2 · Пензенская область · Affinity 75.8%" },
  { rank: 36, slug: "kursk", name: "Курск", inCity: "в Курске", yandexRegionId: 8, priorityTier: 2, wordstatMonthlyDemand: 317, truckDemand: 99, contractDemand: 29, affinityIndex: 81.7, hubNote: "Tier 2 · Курская область · Affinity 81.7%" },
  { rank: 37, slug: "orenburg", name: "Оренбург", inCity: "в Оренбурге", yandexRegionId: 48, priorityTier: 2, wordstatMonthlyDemand: 315, truckDemand: 89, contractDemand: 29, affinityIndex: 112.9, hubNote: "Tier 2 · Оренбургская область · Affinity 112.9%" },
  { rank: 38, slug: "belgorod", name: "Белгород", inCity: "в Белгороде", yandexRegionId: 4, priorityTier: 2, wordstatMonthlyDemand: 309, truckDemand: 115, contractDemand: 32, affinityIndex: 98.1, hubNote: "Tier 2 · Белгородская область · Affinity 98.1%" },
  { rank: 39, slug: "novokuznetsk", name: "Новокузнецк", inCity: "в Новокузнецке", yandexRegionId: 237, priorityTier: 2, wordstatMonthlyDemand: 294, truckDemand: 52, contractDemand: 122, affinityIndex: 61.4, hubNote: "Tier 2 · Кемеровская область (Кузбасс) · Affinity 61.4%" },
  { rank: 40, slug: "kemerovo", name: "Кемерово", inCity: "в Кемерово", yandexRegionId: 64, priorityTier: 2, wordstatMonthlyDemand: 292, truckDemand: 69, contractDemand: 87, affinityIndex: 69.2, hubNote: "Tier 2 · Кемеровская область (Кузбасс) · Affinity 69.2%" },
  { rank: 41, slug: "bryansk", name: "Брянск", inCity: "в Брянске", yandexRegionId: 191, priorityTier: 2, wordstatMonthlyDemand: 289, truckDemand: 109, contractDemand: 21, affinityIndex: 97.6, hubNote: "Tier 2 · Брянская область · Affinity 97.6%" },
  { rank: 42, slug: "simferopol", name: "Симферополь", inCity: "в Симферополи", yandexRegionId: 146, priorityTier: 2, wordstatMonthlyDemand: 283, truckDemand: 90, contractDemand: 17, affinityIndex: 139.6, hubNote: "Tier 2 · Республика Крым · Affinity 139.6%" },
  { rank: 43, slug: "cheboksary", name: "Чебоксары", inCity: "в Чебоксарах", yandexRegionId: 45, priorityTier: 2, wordstatMonthlyDemand: 281, truckDemand: 65, contractDemand: 30, affinityIndex: 60.7, hubNote: "Tier 2 · Чувашская Республика · Affinity 60.7%" },
  { rank: 44, slug: "stavropol", name: "Ставрополь", inCity: "в Ставрополи", yandexRegionId: 36, priorityTier: 2, wordstatMonthlyDemand: 279, truckDemand: 80, contractDemand: 31, affinityIndex: 88.4, hubNote: "Tier 2 · Ставропольский край · Affinity 88.4%" },
  { rank: 45, slug: "balashikha", name: "Балашиха", inCity: "в Балашихе", yandexRegionId: 10716, priorityTier: 2, wordstatMonthlyDemand: 278, truckDemand: 92, contractDemand: 30, affinityIndex: 86.7, hubNote: "Tier 2 · Москва и область · Affinity 86.7%" },
  { rank: 46, slug: "khimki", name: "Химки", inCity: "в Химках", yandexRegionId: 10758, priorityTier: 3, wordstatMonthlyDemand: 268, truckDemand: 74, contractDemand: 37, affinityIndex: 76.9, hubNote: "Tier 3 · Москва и область · Affinity 76.9%" },
  { rank: 47, slug: "chita", name: "Чита", inCity: "в Чите", yandexRegionId: 68, priorityTier: 3, wordstatMonthlyDemand: 247, truckDemand: 75, contractDemand: 83, affinityIndex: 72.8, hubNote: "Tier 3 · Забайкальский край · Affinity 72.8%" },
  { rank: 48, slug: "tambov", name: "Тамбов", inCity: "в Тамбове", yandexRegionId: 13, priorityTier: 3, wordstatMonthlyDemand: 229, truckDemand: 72, contractDemand: 7, affinityIndex: 101.5, hubNote: "Tier 3 · Тамбовская область · Affinity 101.5%" },
  { rank: 49, slug: "orel", name: "Орёл", inCity: "в Орле", yandexRegionId: 10, priorityTier: 3, wordstatMonthlyDemand: 222, truckDemand: 59, contractDemand: 15, affinityIndex: 92.6, hubNote: "Tier 3 · Орловская область · Affinity 92.6%" },
  { rank: 50, slug: "sochi", name: "Сочи", inCity: "в Сочи", yandexRegionId: 239, priorityTier: 3, wordstatMonthlyDemand: 215, truckDemand: 25, contractDemand: 36, affinityIndex: 60.2, hubNote: "Tier 3 · Краснодарский край · Affinity 60.2%" },
  { rank: 51, slug: "surgut", name: "Сургут", inCity: "в Сургуте", yandexRegionId: 973, priorityTier: 3, wordstatMonthlyDemand: 213, truckDemand: 67, contractDemand: 42, affinityIndex: 89.5, hubNote: "Tier 3 · Ханты-Мансийский автономный округ - Югра · Affinity 89.5%" },
  { rank: 52, slug: "ulan-ude", name: "Улан-Удэ", inCity: "в Улан-Удэ", yandexRegionId: 198, priorityTier: 3, wordstatMonthlyDemand: 213, truckDemand: 60, contractDemand: 89, affinityIndex: 79.3, hubNote: "Tier 3 · Республика Бурятия · Affinity 79.3%" },
  { rank: 53, slug: "kaliningrad", name: "Калининград", inCity: "в Калининграде", yandexRegionId: 22, priorityTier: 3, wordstatMonthlyDemand: 213, truckDemand: 38, contractDemand: 19, affinityIndex: 70.2, hubNote: "Tier 3 · Калининградская область · Affinity 70.2%" },
  { rank: 54, slug: "cherepovets", name: "Череповец", inCity: "в Череповце", yandexRegionId: 968, priorityTier: 3, wordstatMonthlyDemand: 212, truckDemand: 96, contractDemand: 22, affinityIndex: 87.1, hubNote: "Tier 3 · Вологодская область · Affinity 87.1%" },
  { rank: 55, slug: "ivanovo", name: "Иваново", inCity: "в Иваново", yandexRegionId: 5, priorityTier: 3, wordstatMonthlyDemand: 210, truckDemand: 62, contractDemand: 9, affinityIndex: 60.4, hubNote: "Tier 3 · Ивановская область · Affinity 60.4%" },
  { rank: 56, slug: "vladimir", name: "Владимир", inCity: "в Владимире", yandexRegionId: 192, priorityTier: 3, wordstatMonthlyDemand: 201, truckDemand: 62, contractDemand: 20, affinityIndex: 77.4, hubNote: "Tier 3 · Владимирская область · Affinity 77.4%" },
  { rank: 57, slug: "smolensk", name: "Смоленск", inCity: "в Смоленске", yandexRegionId: 12, priorityTier: 3, wordstatMonthlyDemand: 197, truckDemand: 62, contractDemand: 9, affinityIndex: 108.8, hubNote: "Tier 3 · Смоленская область · Affinity 108.8%" },
  { rank: 58, slug: "tomsk", name: "Томск", inCity: "в Томске", yandexRegionId: 67, priorityTier: 3, wordstatMonthlyDemand: 188, truckDemand: 38, contractDemand: 81, affinityIndex: 49.6, hubNote: "Tier 3 · Томская область · Affinity 49.6%" },
  { rank: 59, slug: "pskov", name: "Псков", inCity: "в Пскове", yandexRegionId: 25, priorityTier: 3, wordstatMonthlyDemand: 186, truckDemand: 82, contractDemand: 4, affinityIndex: 119.6, hubNote: "Tier 3 · Псковская область · Affinity 119.6%" },
  { rank: 60, slug: "sevastopol", name: "Севастополь", inCity: "в Севастополи", yandexRegionId: 959, priorityTier: 3, wordstatMonthlyDemand: 183, truckDemand: 47, contractDemand: 15, affinityIndex: 83.0, hubNote: "Tier 3 · Республика Крым · Affinity 83.0%" },
  { rank: 61, slug: "odintsovo", name: "Одинцово", inCity: "в Одинцово", yandexRegionId: 10743, priorityTier: 3, wordstatMonthlyDemand: 172, truckDemand: 58, contractDemand: 21, affinityIndex: 145.1, hubNote: "Tier 3 · Одинцовский район · Affinity 145.1%" },
  { rank: 62, slug: "abakan", name: "Абакан", inCity: "в Абакане", yandexRegionId: 1095, priorityTier: 3, wordstatMonthlyDemand: 170, truckDemand: 44, contractDemand: 66, affinityIndex: 102.6, hubNote: "Tier 3 · Республика Хакасия · Affinity 102.6%" },
  { rank: 63, slug: "saransk", name: "Саранск", inCity: "в Саранске", yandexRegionId: 42, priorityTier: 3, wordstatMonthlyDemand: 162, truckDemand: 37, contractDemand: 12, affinityIndex: 82.0, hubNote: "Tier 3 · Республика Мордовия · Affinity 82.0%" },
  { rank: 64, slug: "yuzhno-sakhalinsk", name: "Южно-Сахалинск", inCity: "в Южно-Сахалинске", yandexRegionId: 80, priorityTier: 3, wordstatMonthlyDemand: 160, truckDemand: 3, contractDemand: 46, affinityIndex: 111.8, hubNote: "Tier 3 · Сахалинская область · Affinity 111.8%" },
  { rank: 65, slug: "mytishchi", name: "Мытищи", inCity: "в Мытищах", yandexRegionId: 10740, priorityTier: 3, wordstatMonthlyDemand: 158, truckDemand: 47, contractDemand: 11, affinityIndex: 120.3, hubNote: "Tier 3 · Мытищи (городской округ) · Affinity 120.3%" },
  { rank: 66, slug: "lyubertsy", name: "Люберцы", inCity: "в Люберцах", yandexRegionId: 10738, priorityTier: 3, wordstatMonthlyDemand: 158, truckDemand: 32, contractDemand: 6, affinityIndex: 141.9, hubNote: "Tier 3 · Люберцы (городской округ) · Affinity 141.9%" },
  { rank: 67, slug: "astrakhan", name: "Астрахань", inCity: "в Астрахани", yandexRegionId: 37, priorityTier: 3, wordstatMonthlyDemand: 152, truckDemand: 49, contractDemand: 22, affinityIndex: 65.6, hubNote: "Tier 3 · Астраханская область · Affinity 65.6%" },
  { rank: 68, slug: "stary-oskol", name: "Старый Оскол", inCity: "в Старом Осколе", yandexRegionId: 10649, priorityTier: 3, wordstatMonthlyDemand: 149, truckDemand: 64, contractDemand: 5, affinityIndex: 108.6, hubNote: "Tier 3 · Белгородская область · Affinity 108.6%" },
  { rank: 69, slug: "veliky-novgorod", name: "Великий Новгород", inCity: "в Великом Новгороде", yandexRegionId: 24, priorityTier: 3, wordstatMonthlyDemand: 149, truckDemand: 32, contractDemand: 11, affinityIndex: 67.1, hubNote: "Tier 3 · Новгородская область · Affinity 67.1%" },
  { rank: 70, slug: "podolsk", name: "Подольск", inCity: "в Подольске", yandexRegionId: 10747, priorityTier: 3, wordstatMonthlyDemand: 146, truckDemand: 60, contractDemand: 10, affinityIndex: 74.0, hubNote: "Tier 3 · Москва и область · Affinity 74.0%" },
  { rank: 71, slug: "novorossijsk", name: "Новороссийск", inCity: "в Новороссийске", yandexRegionId: 970, priorityTier: 3, wordstatMonthlyDemand: 145, truckDemand: 39, contractDemand: 31, affinityIndex: 57.9, hubNote: "Tier 3 · Краснодарский край · Affinity 57.9%" },
  { rank: 72, slug: "taganrog", name: "Таганрог", inCity: "в Таганроге", yandexRegionId: 971, priorityTier: 3, wordstatMonthlyDemand: 144, truckDemand: 52, contractDemand: 20, affinityIndex: 105.8, hubNote: "Tier 3 · Ростовская область · Affinity 105.8%" },
  { rank: 73, slug: "petrozavodsk", name: "Петрозаводск", inCity: "в Петрозаводске", yandexRegionId: 18, priorityTier: 3, wordstatMonthlyDemand: 142, truckDemand: 47, contractDemand: 11, affinityIndex: 128.0, hubNote: "Tier 3 · Республика Карелия · Affinity 128.0%" },
  { rank: 74, slug: "magnitogorsk", name: "Магнитогорск", inCity: "в Магнитогорске", yandexRegionId: 235, priorityTier: 3, wordstatMonthlyDemand: 138, truckDemand: 39, contractDemand: 13, affinityIndex: 109.9, hubNote: "Tier 3 · Челябинская область · Affinity 109.9%" },
  { rank: 75, slug: "stupino", name: "Ступино", inCity: "в Ступино", yandexRegionId: 10756, priorityTier: 3, wordstatMonthlyDemand: 137, truckDemand: 35, contractDemand: 2, affinityIndex: 92.5, hubNote: "Tier 3 · Ступино (городской округ) · Affinity 92.5%" },
  { rank: 76, slug: "kostroma", name: "Кострома", inCity: "в Костроме", yandexRegionId: 7, priorityTier: 3, wordstatMonthlyDemand: 131, truckDemand: 42, contractDemand: 8, affinityIndex: 70.6, hubNote: "Tier 3 · Костромская область · Affinity 70.6%" },
  { rank: 77, slug: "balakovo", name: "Балаково", inCity: "в Балаково", yandexRegionId: 11143, priorityTier: 3, wordstatMonthlyDemand: 130, truckDemand: 12, contractDemand: 4, affinityIndex: 725.8, hubNote: "Tier 3 · Балаковский район · Affinity 725.8%" },
  { rank: 78, slug: "blagoveshchensk", name: "Благовещенск", inCity: "в Благовещенске", yandexRegionId: 77, priorityTier: 3, wordstatMonthlyDemand: 126, truckDemand: 17, contractDemand: 66, affinityIndex: 51.8, hubNote: "Tier 3 · Амурская область · Affinity 51.8%" },
  { rank: 79, slug: "domodedovo", name: "Домодедово", inCity: "в Домодедово", yandexRegionId: 10725, priorityTier: 3, wordstatMonthlyDemand: 125, truckDemand: 52, contractDemand: 9, affinityIndex: 132.2, hubNote: "Tier 3 · Москва и область · Affinity 132.2%" },
  { rank: 80, slug: "berdsk", name: "Бердск", inCity: "в Бердске", yandexRegionId: 11314, priorityTier: 3, wordstatMonthlyDemand: 125, truckDemand: 6, contractDemand: 96, affinityIndex: 106.6, hubNote: "Tier 3 · Новосибирская область · Affinity 106.6%" },
  { rank: 81, slug: "engels", name: "Энгельс", inCity: "в Энгельсе", yandexRegionId: 11147, priorityTier: 3, wordstatMonthlyDemand: 124, truckDemand: 51, contractDemand: 3, affinityIndex: 99.0, hubNote: "Tier 3 · Энгельсский район · Affinity 99.0%" },
  { rank: 82, slug: "yakutsk", name: "Якутск", inCity: "в Якутске", yandexRegionId: 74, priorityTier: 3, wordstatMonthlyDemand: 123, truckDemand: 16, contractDemand: 49, affinityIndex: 170.5, hubNote: "Tier 3 · Республика Саха (Якутия) · Affinity 170.5%" },
  { rank: 83, slug: "nizhny-tagil", name: "Нижний Тагил", inCity: "в Нижнем Тагиле", yandexRegionId: 11168, priorityTier: 3, wordstatMonthlyDemand: 121, truckDemand: 30, contractDemand: 13, affinityIndex: 86.2, hubNote: "Tier 3 · Свердловская область · Affinity 86.2%" },
  { rank: 84, slug: "murmansk", name: "Мурманск", inCity: "в Мурманске", yandexRegionId: 23, priorityTier: 3, wordstatMonthlyDemand: 117, truckDemand: 39, contractDemand: 6, affinityIndex: 73.0, hubNote: "Tier 3 · Мурманская область · Affinity 73.0%" },
  { rank: 85, slug: "volzhskij", name: "Волжский", inCity: "в Волжскиом", yandexRegionId: 10951, priorityTier: 3, wordstatMonthlyDemand: 116, truckDemand: 44, contractDemand: 7, affinityIndex: 101.1, hubNote: "Tier 3 · Волгоградская область · Affinity 101.1%" },
  { rank: 86, slug: "batajsk", name: "Батайск", inCity: "в Батайске", yandexRegionId: 11033, priorityTier: 3, wordstatMonthlyDemand: 110, truckDemand: 53, contractDemand: 6, affinityIndex: 228.1, hubNote: "Tier 3 · Ростовская область · Affinity 228.1%" },
  { rank: 87, slug: "ussurijsk", name: "Уссурийск", inCity: "в Уссурийске", yandexRegionId: 11426, priorityTier: 3, wordstatMonthlyDemand: 105, truckDemand: 31, contractDemand: 39, affinityIndex: 157.3, hubNote: "Tier 3 · Приморский край · Affinity 157.3%" },
  { rank: 88, slug: "pushkino", name: "Пушкино", inCity: "в Пушкино", yandexRegionId: 10748, priorityTier: 3, wordstatMonthlyDemand: 104, truckDemand: 34, contractDemand: 9, affinityIndex: 153.3, hubNote: "Tier 3 · Пушкинский район · Affinity 153.3%" },
  { rank: 89, slug: "noginsk", name: "Ногинск", inCity: "в Ногинске", yandexRegionId: 10742, priorityTier: 3, wordstatMonthlyDemand: 103, truckDemand: 54, contractDemand: 3, affinityIndex: 202.8, hubNote: "Tier 3 · Богородский (городской округ) · Affinity 202.8%" },
  { rank: 90, slug: "bratsk", name: "Братск", inCity: "в Братске", yandexRegionId: 976, priorityTier: 3, wordstatMonthlyDemand: 103, truckDemand: 13, contractDemand: 51, affinityIndex: 128.1, hubNote: "Tier 3 · Иркутская область · Affinity 128.1%" },
  { rank: 91, slug: "kurgan", name: "Курган", inCity: "в Кургане", yandexRegionId: 53, priorityTier: 3, wordstatMonthlyDemand: 100, truckDemand: 25, contractDemand: 21, affinityIndex: 47.5, hubNote: "Tier 3 · Курганская область · Affinity 47.5%" },
  { rank: 92, slug: "bijsk", name: "Бийск", inCity: "в Бийске", yandexRegionId: 975, priorityTier: 3, wordstatMonthlyDemand: 100, truckDemand: 15, contractDemand: 42, affinityIndex: 98.2, hubNote: "Tier 3 · Алтайский край · Affinity 98.2%" },
  { rank: 93, slug: "zlatoust", name: "Златоуст", inCity: "в Златоусте", yandexRegionId: 11202, priorityTier: 3, wordstatMonthlyDemand: 99, truckDemand: 42, contractDemand: 16, affinityIndex: 162.8, hubNote: "Tier 3 · Челябинская область · Affinity 162.8%" },
  { rank: 94, slug: "mozyr", name: "Мозырь", inCity: "в Мозыри", yandexRegionId: 21274, priorityTier: 3, wordstatMonthlyDemand: 96, truckDemand: 3, contractDemand: 0, affinityIndex: 593.0, hubNote: "Tier 3 · Мозырский район · Affinity 593.0%" },
  { rank: 95, slug: "shakhty", name: "Шахты", inCity: "в Шахтах", yandexRegionId: 11053, priorityTier: 3, wordstatMonthlyDemand: 95, truckDemand: 26, contractDemand: 13, affinityIndex: 116.7, hubNote: "Tier 3 · Ростовская область · Affinity 116.7%" },
  { rank: 96, slug: "syktyvkar", name: "Сыктывкар", inCity: "в Сыктывкаре", yandexRegionId: 19, priorityTier: 3, wordstatMonthlyDemand: 94, truckDemand: 29, contractDemand: 6, affinityIndex: 68.2, hubNote: "Tier 3 · Республика Коми · Affinity 68.2%" },
  { rank: 97, slug: "iskitim", name: "Искитим", inCity: "в Искитиме", yandexRegionId: 20100, priorityTier: 3, wordstatMonthlyDemand: 92, truckDemand: 5, contractDemand: 77, affinityIndex: 165.1, hubNote: "Tier 3 · Новосибирская область · Affinity 165.1%" },
  { rank: 98, slug: "komsomolsk-na-amure", name: "Комсомольск-на-Амуре", inCity: "в Комсомольске-на-Амуре", yandexRegionId: 11453, priorityTier: 3, wordstatMonthlyDemand: 91, truckDemand: 22, contractDemand: 10, affinityIndex: 118.7, hubNote: "Tier 3 · Хабаровский край · Affinity 118.7%" },
  { rank: 99, slug: "novocherkassk", name: "Новочеркасск", inCity: "в Новочеркасске", yandexRegionId: 238, priorityTier: 3, wordstatMonthlyDemand: 91, truckDemand: 21, contractDemand: 11, affinityIndex: 108.4, hubNote: "Tier 3 · Ростовская область · Affinity 108.4%" },
  { rank: 100, slug: "vladikavkaz", name: "Владикавказ", inCity: "в Владикавказе", yandexRegionId: 33, priorityTier: 3, wordstatMonthlyDemand: 90, truckDemand: 32, contractDemand: 3, affinityIndex: 149.9, hubNote: "Tier 3 · Республика Северная Осетия — Алания · Affinity 149.9%" },
];

export const POPULAR_MODELS: Array<{
  brand: string;
  brandName: string;
  model: string;
  modelName: string;
  vin: string;
  segment: "passenger" | "truck" | "lcv" | "moto";
}> = [
  { brand: "kia", brandName: "Kia", model: "rio", modelName: "Rio IV", vin: "Z94K241BAKR148920", segment: "passenger" },
  { brand: "kia", brandName: "Kia", model: "sportage", modelName: "Sportage V", vin: "Z94K241BAKR148920", segment: "passenger" },
  { brand: "kia", brandName: "Kia", model: "k5", modelName: "K5", vin: "Z94K241BAKR148920", segment: "passenger" },
  { brand: "kia", brandName: "Kia", model: "ceed", modelName: "Ceed CD", vin: "Z94K241BAKR148920", segment: "passenger" },
  { brand: "hyundai", brandName: "Hyundai", model: "solaris", modelName: "Solaris II", vin: "Z94K241BAKR148920", segment: "passenger" },
  { brand: "hyundai", brandName: "Hyundai", model: "creta", modelName: "Creta II", vin: "Z94K241BAKR148920", segment: "passenger" },
  { brand: "hyundai", brandName: "Hyundai", model: "tucson", modelName: "Tucson NX4", vin: "Z94K241BAKR148920", segment: "passenger" },
  { brand: "lada", brandName: "Lada", model: "vesta", modelName: "Vesta NG", vin: "XTAGFL110PY712345", segment: "passenger" },
  { brand: "lada", brandName: "Lada", model: "granta", modelName: "Granta FL", vin: "XTAGFL110PY712345", segment: "passenger" },
  { brand: "lada", brandName: "Lada", model: "largus", modelName: "Largus", vin: "XTAGFL110PY712345", segment: "passenger" },
  { brand: "lada", brandName: "Lada", model: "niva-travel", modelName: "Niva Travel", vin: "XTAGFL110PY712345", segment: "passenger" },
  { brand: "geely", brandName: "Geely", model: "monjaro", modelName: "Monjaro", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "geely", brandName: "Geely", model: "coolray", modelName: "Coolray", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "geely", brandName: "Geely", model: "atlas-pro", modelName: "Atlas Pro", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "geely", brandName: "Geely", model: "emgrand", modelName: "Emgrand", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "chery", brandName: "Chery", model: "tiggo-7-pro", modelName: "Tiggo 7 Pro Max", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "chery", brandName: "Chery", model: "tiggo-4-pro", modelName: "Tiggo 4 Pro", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "chery", brandName: "Chery", model: "tiggo-8-pro-max", modelName: "Tiggo 8 Pro Max", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "haval", brandName: "Haval", model: "jolion", modelName: "Jolion", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "haval", brandName: "Haval", model: "f7", modelName: "F7 / F7x", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "haval", brandName: "Haval", model: "dargo", modelName: "Dargo", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "haval", brandName: "Haval", model: "m6", modelName: "M6", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "changan", brandName: "Changan", model: "cs35-plus", modelName: "CS35 Plus", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "changan", brandName: "Changan", model: "cs55-plus", modelName: "CS55 Plus / UNI-S", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "omoda", brandName: "Omoda", model: "c5", modelName: "C5", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "exeed", brandName: "Exeed", model: "txl", modelName: "TXL", vin: "L6T7942Z5PN084512", segment: "passenger" },
  { brand: "toyota", brandName: "Toyota", model: "camry", modelName: "Camry XV70", vin: "XW7BF4HK60S123456", segment: "passenger" },
  { brand: "toyota", brandName: "Toyota", model: "rav4", modelName: "RAV4 XA50", vin: "XW7BF4HK60S123456", segment: "passenger" },
  { brand: "toyota", brandName: "Toyota", model: "corolla", modelName: "Corolla E210", vin: "XW7BF4HK60S123456", segment: "passenger" },
  { brand: "toyota", brandName: "Toyota", model: "land-cruiser", modelName: "Land Cruiser Prado / 300", vin: "XW7BF4HK60S123456", segment: "passenger" },
  { brand: "bmw", brandName: "BMW", model: "x5-g05", modelName: "X5 G05 30d", vin: "WBACR61090LJ98231", segment: "passenger" },
  { brand: "bmw", brandName: "BMW", model: "3-series-g20", modelName: "3 Series G20", vin: "WBACR61090LJ98231", segment: "passenger" },
  { brand: "bmw", brandName: "BMW", model: "5-series-g30", modelName: "5 Series G30", vin: "WBACR61090LJ98231", segment: "passenger" },
  { brand: "vw", brandName: "Volkswagen", model: "polo", modelName: "Polo VI", vin: "WBACR61090LJ98231", segment: "passenger" },
  { brand: "vw", brandName: "Volkswagen", model: "tiguan", modelName: "Tiguan II", vin: "WBACR61090LJ98231", segment: "passenger" },
  { brand: "skoda", brandName: "Skoda", model: "octavia", modelName: "Octavia A7/A8", vin: "WBACR61090LJ98231", segment: "passenger" },
  { brand: "skoda", brandName: "Skoda", model: "rapid", modelName: "Rapid II", vin: "WBACR61090LJ98231", segment: "passenger" },
  { brand: "renault", brandName: "Renault", model: "logan", modelName: "Logan II", vin: "XTAGFL110PY712345", segment: "passenger" },
  { brand: "renault", brandName: "Renault", model: "duster", modelName: "Duster II", vin: "XTAGFL110PY712345", segment: "passenger" },
  { brand: "nissan", brandName: "Nissan", model: "qashqai", modelName: "Qashqai J11", vin: "XW7BF4HK60S123456", segment: "passenger" },
  { brand: "nissan", brandName: "Nissan", model: "x-trail", modelName: "X-Trail T32", vin: "XW7BF4HK60S123456", segment: "passenger" },
  { brand: "sitrak", brandName: "SITRAK", model: "c7h", modelName: "C7H 4x2 (Тягач)", vin: "LZZ5CLVB8PN109842", segment: "truck" },
  { brand: "kamaz", brandName: "КАМАЗ", model: "54901", modelName: "54901 К5", vin: "XTC549015P2567891", segment: "truck" },
  { brand: "kamaz", brandName: "КАМАЗ", model: "65115", modelName: "65115 Самосвал", vin: "XTC549015P2567891", segment: "truck" },
  { brand: "shacman", brandName: "Shacman", model: "x3000", modelName: "X3000 6x4", vin: "LZGJLDR44PX044210", segment: "truck" },
  { brand: "faw", brandName: "FAW", model: "j7", modelName: "J7 4x2 (Тягач)", vin: "LZZ5CLVB8PN109842", segment: "truck" },
  { brand: "dongfeng", brandName: "Dongfeng", model: "gx", modelName: "GX 4x2", vin: "LZZ5CLVB8PN109842", segment: "truck" },
  { brand: "howo", brandName: "HOWO", model: "t5g", modelName: "T5G / A7", vin: "LZGJLDR44PX044210", segment: "truck" },
  { brand: "volvo", brandName: "Volvo", model: "fh", modelName: "FH 460", vin: "YV2RT40A8LA856120", segment: "truck" },
  { brand: "gazel", brandName: "ГАЗель", model: "next", modelName: "Next ЦМФ", vin: "X96A31R32P0921145", segment: "lcv" },
  { brand: "honda", brandName: "Honda", model: "cbr600rr", modelName: "CBR600RR", vin: "JH2PC4008MK401122", segment: "moto" },
  { brand: "yamaha", brandName: "Yamaha", model: "mt-07", modelName: "MT-07", vin: "JYARM04E000051289", segment: "moto" },
  { brand: "bmw", brandName: "BMW Motorrad", model: "r1250gs", modelName: "R1250GS", vin: "WB10J9105MZ778810", segment: "moto" },
];

export const PART_SLUGS: Array<{
  slug: string;
  title: string;
  query: string;
  systemGroup: string;
  monthlyDemand: number;
}> = [
  { slug: "motornoe-maslo", title: "Моторное масло", query: "моторное масло 5W-30 синтетика", systemGroup: "Масла и спецжидкости", monthlyDemand: 288731 },
  { slug: "antifriz", title: "Антифриз G12+/G12++", query: "антифриз охлаждающая жидкость", systemGroup: "Масла и спецжидкости", monthlyDemand: 151703 },
  { slug: "amortizatory", title: "Амортизаторы и стойки", query: "амортизаторы подвески", systemGroup: "Подвеска и рулевое", monthlyDemand: 86720 },
  { slug: "akkumulyator-akb", title: "Аккумулятор (АКБ)", query: "аккумулятор автомобильный AGM/EFB", systemGroup: "Электрика, АКБ и датчики", monthlyDemand: 75316 },
  { slug: "tormoznye-kolodki", title: "Тормозные колодки", query: "передние тормозные колодки", systemGroup: "Тормозная система", monthlyDemand: 65974 },
  { slug: "termostat", title: "Термостат и корпус", query: "термостат двигателя", systemGroup: "Охлаждение и климат", monthlyDemand: 65051 },
  { slug: "glushitel", title: "Глушитель и выхлоп", query: "глушитель и гофра выхлопа", systemGroup: "Топливная система и выхлоп", monthlyDemand: 61476 },
  { slug: "tormoznye-diski", title: "Тормозные диски", query: "передние тормозные диски", systemGroup: "Тормозная система", monthlyDemand: 56596 },
  { slug: "maslyanyj-filtr", title: "Масляный фильтр", query: "фильтр масляный двигателя", systemGroup: "Расходники ТО и фильтры", monthlyDemand: 55960 },
  { slug: "svechi-zazhiganiya", title: "Свечи зажигания", query: "свечи зажигания иридиевые", systemGroup: "Электрика, АКБ и датчики", monthlyDemand: 48716 },
  { slug: "transmissionnoe-maslo", title: "Масло трансмиссионное и АКПП", query: "масло трансмиссионное и ATF", systemGroup: "Масла и спецжидкости", monthlyDemand: 44413 },
  { slug: "shrus", title: "ШРУС наружный и внутренний", query: "ШРУС приводного вала", systemGroup: "Подвеска и рулевое", monthlyDemand: 41949 },
  { slug: "rulevaya-rejka", title: "Рулевая рейка", query: "рулевая рейка и тяги", systemGroup: "Подвеска и рулевое", monthlyDemand: 40911 },
  { slug: "vozdushnyj-filtr", title: "Воздушный фильтр", query: "фильтр воздушный двигателя", systemGroup: "Расходники ТО и фильтры", monthlyDemand: 39613 },
  { slug: "toplivnyj-filtr", title: "Топливный фильтр", query: "фильтр топливный", systemGroup: "Расходники ТО и фильтры", monthlyDemand: 30648 },
  { slug: "shchetki-stekloochistitelya", title: "Щётки стеклоочистителя", query: "бескаркасные щётки стеклоочистителя", systemGroup: "Расходники ТО и фильтры", monthlyDemand: 29575 },
  { slug: "kontraktnyj-dvigatel", title: "Контрактный двигатель", query: "контрактный двигатель и АКПП OEM", systemGroup: "Контрактные агрегаты OEM", monthlyDemand: 28912 },
  { slug: "sajlentblok", title: "Сайлентблоки и рычаги", query: "сайлентблоки и рычаги подвески", systemGroup: "Подвеска и рулевое", monthlyDemand: 28261 },
  { slug: "katushka-zazhiganiya", title: "Катушка зажигания", query: "катушка зажигания", systemGroup: "Электрика, АКБ и датчики", monthlyDemand: 23486 },
  { slug: "radiator-ohlazhdeniya", title: "Радиатор охлаждения", query: "радиатор охлаждения двигателя", systemGroup: "Охлаждение и климат", monthlyDemand: 20870 },
  { slug: "benzonasos", title: "Бензонасос и модуль", query: "топливный насос бензонасос", systemGroup: "Топливная система и выхлоп", monthlyDemand: 20842 },
  { slug: "stojka-stabilizatora", title: "Стойка стабилизатора", query: "стойка стабилизатора и втулки", systemGroup: "Подвеска и рулевое", monthlyDemand: 15574 },
  { slug: "salonnyj-filtr", title: "Салонный угольный фильтр", query: "фильтр салона угольный", systemGroup: "Расходники ТО и фильтры", monthlyDemand: 15559 },
  { slug: "sharovaya-opora", title: "Шаровая опора", query: "шаровая опора подвески", systemGroup: "Подвеска и рулевое", monthlyDemand: 15236 },
  { slug: "stupitsa-podshipnik", title: "Ступица и подшипник", query: "ступица передняя и подшипник", systemGroup: "Подвеска и рулевое", monthlyDemand: 13365 },
  { slug: "rulevoj-nakonechnik", title: "Рулевой наконечник и тяга", query: "рулевой наконечник и тяга", systemGroup: "Подвеска и рулевое", monthlyDemand: 13359 },
  { slug: "stseplenie-komplekt", title: "Комплект сцепления", query: "комплект сцепления и выжимной", systemGroup: "Трансмиссия и сцепление", monthlyDemand: 11092 },
  { slug: "komplekt-to", title: "Комплект фильтров для ТО", query: "комплект ТО масляный воздушный салонный фильтры", systemGroup: "Расходники ТО и фильтры", monthlyDemand: 1078 },
  { slug: "pnevmosistema-saf", title: "Пневмосистема и детали осей SAF", query: "осушитель воздуха и колодки оси SAF", systemGroup: "Грузовые и Мото", monthlyDemand: 1991 },
  { slug: "tsep-i-zvezdy-moto", title: "Цепь и звёзды мото", query: "цепь приводная 525 и колодки", systemGroup: "Грузовые и Мото", monthlyDemand: 740 },
];

export const POPULAR_OEM_ARTICLES: Array<{
  article: string;
  brand: string;
  name: string;
  vin: string;
  segment: "passenger" | "truck" | "lcv" | "moto";
}> = [
  { article: "26300-35505", brand: "Hyundai/Kia Mobis", name: "Фильтр масляный двигателя 1.6 G4FG", vin: "Z94K241BAKR148920", segment: "passenger" },
  { article: "58101-H0A10", brand: "Hyundai/Kia Mobis", name: "Колодки тормозные передние Kia Rio IV", vin: "Z94K241BAKR148920", segment: "passenger" },
  { article: "34116887397", brand: "BMW Original", name: "Диск тормозной передний BMW X5 G05 348 мм", vin: "WBACR61090LJ98231", segment: "passenger" },
  { article: "34116889570", brand: "BMW Original", name: "Колодки тормозные передние BMW X5 G05", vin: "WBACR61090LJ98231", segment: "passenger" },
  { article: "4329012232", brand: "WABCO", name: "Патрон осушителя воздуха SITRAK / КАМАЗ", vin: "LZZ5CLVB8PN109842", segment: "truck" },
  { article: "3057008500", brand: "SAF-Holland", name: "Колодки тормозные оси полуприцепа SAF BI9", vin: "LZZ5CLVB8PN109842", segment: "truck" },
  { article: "LF17356", brand: "Fleetguard / Cummins", name: "Фильтр масляный ГАЗель Next Cummins ISF 2.8", vin: "X96A31R32P0921145", segment: "lcv" },
  { article: "FS19925", brand: "Fleetguard", name: "Топливный сепаратор ГАЗель Next ISF 2.8", vin: "X96A31R32P0921145", segment: "lcv" },
  { article: "06455-MEL-D22", brand: "Honda / Nissin", name: "Колодки тормозные передние Honda CBR600RR", vin: "JH2PC4008MK401122", segment: "moto" },
];

export function resolveCity(slug: string): CityMeta {
  const found = CITIES.find((c) => c.slug === slug.toLowerCase());
  return (
    found || {
      rank: 99,
      slug,
      name: slug.toUpperCase(),
      inCity: `в г. ${slug}`,
      yandexRegionId: 225,
      priorityTier: 3,
      wordstatMonthlyDemand: 0,
      truckDemand: 0,
      contractDemand: 0,
      affinityIndex: 100,
      hubNote: "Федеральная сеть VIN.AI + СДЭК / ТК",
    }
  );
}
