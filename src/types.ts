export enum TokenKind {
  CHARACTER = "character",
  ASSET = "asset"
}

export enum RollResolutionMode {
  NONE = "none",
  ATTACK_VS_ARMOR_CLASS = "attackVsArmorClass",
  APPLY_DAMAGE = "applyDamage",
  HEAL_SELF = "healSelf",
  APPLY_TEMPORARY_HIT_POINTS = "applyTemporaryHitPoints",
  APPLY_TO_SELF = "applyToSelf"
}

export enum RollLogEntryType {
  ROLL_CREATED = "rollCreated",
  ROLL_RESOLVED = "rollResolved",
  ROLL_BLOCKED = "rollBlocked"
}

export enum D20TestType {
  ATTACK_ROLL = "attackRoll",
  ABILITY_CHECK = "abilityCheck",
  SAVING_THROW = "savingThrow",
  INITIATIVE = "initiative"
}

export enum D20DisadvantageSource {
  STRONG_WIND = "strongWind",
  SANDSTORM = "sandstorm",
  PRECIPITATION = "precipitation",
  LIGHTLY_OBSCURED = "lightlyObscured",
  HEAT_ARMOR = "heatArmor",
  HOSTILE = "hostile",
  TRAVEL_PACE = "travelPace",
  SURPRISE = "surprise",
  HEAVY_WEAPON = "heavyWeapon",
  UNDERWATER = "underwater",
  LONG_RANGE = "longRange",
  UNTRAINED_ARMOR = "untrainedArmor"
}

export enum RollModifierType {
  NONE = "none",
  CLASS_LEVEL = "classLevel",
  PROFICIENCY_BONUS = "proficiencyBonus",
  ABILITY_MODIFIER = "abilityModifier"
}

export enum SheetSectionType {
  ATTACKS = "attacks",
  RESOURCES = "resources",
  FEATURES = "features",
  ABILITIES = "abilities",
  ABILITY_SCORES = "abilityScores",
  SPELLS = "spells",
  DICE_ROLLER = "diceRoller"
}

export enum AbilityRollType {
  CHECK = "check",
  SAVE = "save",
  DEATH_SAVE = "deathSave"
}

export type Token = {
  id: string;
  kind: TokenKind;
  name: string;
  owner: string;
  color: string;
  x: number;
  y: number;
  radius: number;
  inScene: boolean;
  avatarUrl?: string;
  lockedBy?: string;
};

export type PlayerSummary = {
  id: string;
  name: string;
};

export type RevealedArea = {
  x: number;
  y: number;
  radius: number;
};

export type FogState = {
  hideMode: boolean;
  brushSize: number;
  revealedAreas: RevealedArea[];
};

export type Board = {
  id: string;
  name: string;
  width: number;
  height: number;
  url?: string;
};

export type Asset = {
  id: string;
  kind: TokenKind.ASSET;
  name: string;
  avatarUrl: string;
};

export type InitiativeResult = {
  tableRoll?: boolean;
  recovered?: string[];
  swap?: { draft: string; source: string; allies: string[] };
  advantageFeatures?: string[];
  participantId: string;
  die: number;
  modifier: number;
  total: number;
};

export type EncounterParticipant = {
  independentInitiative?: number;
  participantId: string;
  initiative: number;
};

export type EncounterState = {
  openingOrder?: string[];
  extraTurn?: boolean;
  encounterId: string;
  participants: EncounterParticipant[];
  currentParticipantId: string;
  currentIndex: number;
  round: number;
  turnId: string;
  status: "active" | "transitioning";
  transitionBoundary?: "start" | "end" | null;
  transitionPhase?: "endEffects" | "advance" | "startEffects" | "startTriggers" | "startHazards" | "startIce" | "complete" | null;
  participantStates: {
    kindling?: {id: string; location: string; turns: number};
    mountId?: string;
    controlling?: boolean;
    directedThisTurn?: boolean;
    attackHelp: { id: string; target: string; allies: string[] }[];
    checkHelp: { id: string; target: string; label: string }[];
    participantId: string;
    resources: { resource: ResourceId; current: number; maximum: number }[];
    allowances: {
      resource: ResourceId;
      amount: number;
      sourceResource: ResourceId;
      sourceGrantIndex: number;
      allowedCategories: ("attack" | "magic" | "feature" | "item" | "other")[];
      expires: "turnStart" | "turnEnd" | "roundEnd" | "encounterEnd";
    }[];
    activeActions: {
      key: {
        kind: "attackAction" | "strikeSequence" | "spell" | "feature" | "item";
        sourceId: string;
        optionId: string;
      };
      category: "attack" | "magic" | "feature" | "item" | "other";
      remainingParts: number;
    }[];
    castLevelledSpell?: boolean;
    usedQuickenedSpell?: boolean;
    interactionUsages: {
      resource: ResourceId;
      scope: "onceOnOwnTurn" | "onceOnAnyTurn" | "oncePerRound" | "untilNextTurn";
      turnId: string;
      round: number;
    }[];
  }[];
};

export type SightDeclaration = {
  requiresSight?: boolean;
  heavilyObscured?: boolean;
  blindsightFeet?: number;
  sightDistance?: number;
  totalCover?: boolean;
};

export type AbilityCheckRequest = SightDeclaration & { requiresHearing?: boolean; lightlyObscured?: boolean; skill?: string; mapItem?: string; wayfinding?: boolean; crowbar?: string; leverage?: boolean } & (
  | { ability: string; difficultyClass?: number; tool?: string; task?: never }
  | { ability: AbilityType; difficultyClass: number; tool: string; task: number }
);

export type AbilityType = "strength" | "dexterity" | "constitution" | "intelligence" | "wisdom" | "charisma";
export type ConditionType =
  | "bane"
  | "banished"
  | "barkskin"
  | "blinded"
  | "bladeWard"
  | "blessed"
  | "blurred"
  | "calmEmotionsImmunity"
  | "calmEmotionsIndifferent"
  | "charmed"
  | "commandApproach"
  | "commandDrop"
  | "commandFlee"
  | "commandGrovel"
  | "commandHalt"
  | "darkvision"
  | "dead"
  | "deafened"
  | "enhanceAbilityCharisma"
  | "enhanceAbilityDexterity"
  | "enhanceAbilityIntelligence"
  | "enhanceAbilityStrength"
  | "enhanceAbilityWisdom"
  | "enlarged"
  | "exhaustion"
  | "expeditiousRetreat"
  | "faerieFire"
  | "featherFall"
  | "fullCover"
  | "flying"
  | "frightened"
  | "grappled"
  | "guidance"
  | "halfCover"
  | "hasted"
  | "heavilyObscured"
  | "heroism"
  | "incapacitated"
  | "invisible"
  | "jump"
  | "levitating"
  | "longstrider"
  | "mageArmor"
  | "paralyzed"
  | "petrified"
  | "phantasmalKiller"
  | "passWithoutTrace"
  | "poisoned"
  | "prone"
  | "protectionFromPoison"
  | "rayOfEnfeeblement"
  | "reduced"
  | "resistantAcid"
  | "resistantBludgeoning"
  | "resistantCold"
  | "resistantFire"
  | "resistantForce"
  | "resistantLightning"
  | "resistantNecrotic"
  | "resistantPiercing"
  | "resistantPoison"
  | "resistantPsychic"
  | "resistantRadiant"
  | "resistantSlashing"
  | "resistantThunder"
  | "resistanceAcid"
  | "resistanceBludgeoning"
  | "resistanceCold"
  | "resistanceFire"
  | "resistanceForce"
  | "resistanceLightning"
  | "resistanceNecrotic"
  | "resistancePiercing"
  | "resistancePoison"
  | "resistancePsychic"
  | "resistanceRadiant"
  | "resistanceSlashing"
  | "resistanceThunder"
  | "restrained"
  | "shielded"
  | "shieldOfFaith"
  | "shillelagh"
  | "slowed"
  | "stable"
  | "stunned"
  | "synapticStatic"
  | "threeQuartersCover"
  | "unconscious"
  | "seeInvisibility"
  | "wardingBond"
  | "zoneOfTruth";
export type ConditionDuration = "manual" | "untilShortRest" | "untilLongRest";
export type ProgressionChoiceType = "hitPoints" | "abilityScoreImprovement" | "featAbilityScoreIncrease" | "feat" | "skillProficiencies" | "expertise" | "subclass" | "fightingStyle" | "battleMasterManeuvers" | "arcaneShots" | "runes" | "spells";
export type DamageType =
  | "acid"
  | "bludgeoning"
  | "cold"
  | "fire"
  | "force"
  | "lightning"
  | "necrotic"
  | "piercing"
  | "poison"
  | "psychic"
  | "radiant"
  | "slashing"
  | "thunder";
export type CreatureType =
  | "aberration"
  | "beast"
  | "celestial"
  | "construct"
  | "dragon"
  | "elemental"
  | "fey"
  | "fiend"
  | "giant"
  | "humanoid"
  | "monstrosity"
  | "ooze"
  | "plant"
  | "undead";
export type DiceType = "d4" | "d6" | "d8" | "d10" | "d12" | "d20";
export type TimeEconomy = "action" | "bonusAction" | "reaction" | "movement" | "passive" | "special";
export type RestDiceChoice = {
  id: string;
  sheetId: string;
  name: string;
  hp: number;
  maximum: number;
  modifier: number;
  pools: { resource: ResourceId; size: number; left: number }[];
  history: { size: number; value: number; restored: number }[];
};

export type RestTiming = {
  travelMinutes: Record<string, number>;
  marchSaves: string[];
  marchDC: number | null;
  waterMinutes: number;
  draftOptions?: {vehicles: Record<string, number>; pull: Record<string, number>} | null;
  draftLabel?: string | null;
  vessels: { name: string; crew: number; passengers: number; private: number; tons: number; mph: number; river: boolean; sails: boolean }[];
  stage: {
    participants: string[]; altitude: number; acclimated: string[]; terrain: string;
    pace: "Slow" | "Normal" | "Fast" | null; mounted: boolean; sustainedSpeed?: number | null; sustainedMinutes?: number | null;
    voyage: { vessel: string; propulsion: string; wind: string; current: string; dailyHours: number } | null;
  } | null;
  sustainedMph?: number | null;
  encounterDistance?: string | null;
  terrainOptions: string[];
  mountMinutes: number;
  rates: { unit: string; minutes: number; limit: number; label: string; distance: number; totals?: number[] }[];
  trackedSeconds: number;
  waitSeconds: Record<string, number>;
  lightMinutes: Record<string, number>;
  meditationMinutes: number | null;
  meditationOptions: Record<string, number>;
  choice?: RestDiceChoice | null;
  revision: string;
  minutes: number;
  interruptions: number;
  participants: string[];
  remaining: number;
};
export type ThinIce = { revision: string; squares: {
  name: string; dice: number[]; tolerance: number; total: number; broken: boolean;
  occupants: Record<string, number>; other: number;
}[] };

export type ShortRests = { taken: number; target: number | null; timing?: RestTiming };
export type RestType = "none" | "shortRest" | "longRest";
export type ProficiencyLevel = "none" | "proficient" | "expertise";
export type WeaponProperty = "ammunition" | "finesse" | "heavy" | "light" | "reach" | "thrown" | "twoHanded" | "versatile";
export type AttackRangeType = "melee" | "ranged";
export type WeaponCategory = "melee" | "ranged" | "improvised";
export type AttackDamageAbilityModifierMode = "included" | "excluded";
export type AttackKind = "standard" | "twoWeaponFighting" | "opportunity" | "readied";
export type AttackActionType = "standard" | "unarmedStrike" | "thrownWeapon" | "torch";
export type EquipmentSlot = "feet" | "finger" | "head" | "carried" | "mainHand" | "offHand" | "twoHands" | "armor";
export type EquipmentType = "armor" | "gear" | "shield" | "weapon";
export type ArmorCategory = "light" | "medium" | "heavy";
export type SpellSchool = "abjuration" | "conjuration" | "divination" | "enchantment" | "evocation" | "illusion" | "necromancy" | "transmutation";
export type SpellComponent = "verbal" | "somatic" | "material";
export type SpellRangeType = "self" | "touch" | "distance" | "sight" | "unlimited" | "special";
export type SpellAreaShape = "none" | "radius" | "cone" | "cube" | "line" | "cylinder";
export type SpellDurationUnit = "instantaneous" | "round" | "minute" | "hour" | "day" | "untilDispelled" | "special";
export type SpellNoArea = {
  shape: "none";
  shapeLabel: string;
};
export type SpellRadiusArea = {
  radiusFeet: number;
  shape: "radius";
  shapeLabel: string;
  diameterFeet: number;
};
export type SpellConeArea = {
  lengthFeet: number;
  shape: "cone";
  shapeLabel: string;
};
export type SpellCubeArea = {
  sizeFeet: number;
  shape: "cube";
  shapeLabel: string;
};
export type SpellLineArea = {
  lengthFeet: number;
  widthFeet: number;
  shape: "line";
  shapeLabel: string;
};
export type SpellCylinderArea = {
  radiusFeet: number;
  heightFeet: number;
  shape: "cylinder";
  shapeLabel: string;
  diameterFeet: number;
};
export type SpellArea = SpellNoArea | SpellRadiusArea | SpellConeArea | SpellCubeArea | SpellLineArea | SpellCylinderArea;
export type SpellSaveOutcome = "none" | "negates" | "halfDamage" | "partial" | "special";
export type SpellTargeting = {
  willingTouchesPerLevel?: number;
  reactionGroup?: { maximum: number; trigger: string; recipients: string; requirements: string };
  attackNote?: string;
  rangeType: SpellRangeType;
  rangeTypeLabel: string;
  distanceFeet: number;
  area: SpellArea;
  summary: string;
};
export type SpellDuration = {
  unit: SpellDurationUnit;
  unitLabel: string;
  amount: number;
  maximum: boolean;
  summary: string;
};

export type EffectAmount = {
  diceCount?: number;
  diceType?: DiceType;
  staticBonus?: number;
  value?: number;
};
export type AmountScaling = {
  basis: "characterLevel" | "casterLevel" | "spellSlotLevel";
  interval: number;
  additionalDice?: EffectAmount;
  additionalFixedAmount: number;
};
export type AppliedEffect = {
  kind: "damage" | "healing" | "temporaryHitPoints" | "conditionChange" | "maximumHitPoints" | "damageDefense" | "rest" | "movement" | "dropHeld";
  amount?: EffectAmount;
  damageType?: DamageType;
  defense?: "resistance" | "vulnerability" | "immunity";
  condition?: ConditionType;
  operation?: "add" | "remove" | "suppress";
  movementType?: "forced" | "teleport";
  distanceFeet?: number;
  scaling?: AmountScaling[];
  multiplierNumerator?: number;
  multiplierDenominator?: number;
};
export type EffectNode = {
  label?: string;
  description?: string;
  effect?: AppliedEffect | EffectNode;
  effects?: EffectNode[];
  attack?: {
    attackType: "weapon" | "spell";
    ability?: AbilityType;
  };
  contest?: {
    sourceCheck: {
      ability: AbilityType;
      skill?: string;
    };
    targetChecks: {
      ability: AbilityType;
      skill?: string;
    }[];
  };
  onFailure?: EffectNode;
  onSuccess?: EffectNode;
  onHit?: EffectNode;
  onMiss?: EffectNode;
  onSourceWin?: EffectNode;
  onTargetWin?: EffectNode;
  whenTrue?: EffectNode;
  whenFalse?: EffectNode;
  choices?: {
    option: DamageType | ConditionType;
    effect: EffectNode;
  }[];
  instances?: {
    baseInstances: number;
    basis?: "characterLevel" | "casterLevel" | "spellSlotLevel";
    interval: number;
    additionalInstances: number;
    thresholds: number[];
  };
};
export type FeatureMechanics = {
  compulsoryDash?: ConditionType;
  fallReactionReduction?: number;
  firstRoundTurnPenalty?: number;
  readyDartsBlockedBy?: ConditionType;
  hitDefense?: ConditionType;
  activatedEffects: EffectNode[];
  passiveModifiers: unknown[];
  interactions: unknown[];
};
export type ActionControlKind = "attack" | "damage" | "healing" | "temporaryHitPoints" | "effect" | "boundWeaponAttack" | "boundWeaponEffect";
export type EffectActionControl = {
  attackRange?: AttackRangeType;
  kind: ActionControlKind;
  label: string;
  effectIndex?: number;
  instanceCount: number;
  choices: { index: number; label: string }[];
  attackId?: string;
  damageType?: DamageType;
};
export type SpellControlProjection = {
  requiresSpellSlot: boolean;
  allowsFreeCast: boolean;
  actions: EffectActionControl[];
  castOptions: { slotLevel: number; pactSlot: boolean; actions: EffectActionControl[] }[];
};
export type ResourceKind = "spellSlot" | "hitDie" | "featureUse" | "itemCharge" | "ammunition" | "action" | "bonusAction" | "reaction" | "inspiration";
export type ResourceId =
  | "heroicInspiration"
  | "spellSlot"
  | "sorceryPoints"
  | "pactMagicSlots"
  | "eldritchSmite"
  | "jumpSpell"
  | "springingBoots"
  | "favoredEnemy"
  | "paladinsSmite"
  | "hitDieD6"
  | "hitDieD8"
  | "hitDieD10"
  | "hitDieD12"
  | "firstLevelSpellSlots"
  | "secondLevelSpellSlots"
  | "thirdLevelSpellSlots"
  | "fourthLevelSpellSlots"
  | "fifthLevelSpellSlots"
  | "sixthLevelSpellSlots"
  | "seventhLevelSpellSlots"
  | "eighthLevelSpellSlots"
  | "ninthLevelSpellSlots"
  | "persistentRage"
  | "uncannyMetabolism"
  | "rage"
  | "focusPoints"
  | "bardicInspiration"
  | "wildShape"
  | "secondWind"
  | "actionSurge"
  | "indomitable"
  | "arcaneRecovery"
  | "superiorityDice"
  | "psiWarriorPsionicEnergyDice"
  | "soulknifePsionicEnergyDice"
  | "strokeOfLuck"
  | "luckPoints"
  | "mageSlayer"
  | "savageAttacker"
  | "charger"
  | "boonOfCombatProwess"
  | "boonOfDimensionalTravel"
  | "boonOfFate"
  | "boonOfRecovery"
  | "recoverVitality"
  | "magicInitiateFreeCast"
  | "groupRecovery"
  | "knowYourEnemy"
  | "arcaneShot"
  | "unwaveringMark"
  | "wardingManeuver"
  | "fightingSpirit"
  | "strengthBeforeDeath"
  | "steadyAim"
  | "protectionFromEvilAndGood"
  | "giantsMight"
  | "runicShield"
  | "cloudRune"
  | "fireRune"
  | "frostRune"
  | "stoneRune"
  | "hillRune"
  | "stormRune"
  | "unleashIncarnation"
  | "shadowMartyr"
  | "reclaimPotential"
  | "psionicEnergyRecovery"
  | "telekineticMovement"
  | "psiPoweredLeap"
  | "bulwarkOfForce"
  | "telekineticMaster"
  | "spellThief"
  | "wailsFromTheGrave"
  | "soulTrinkets"
  | "voiceOfDeath"
  | "ghostWalk"
  | "bloodthirst"
  | "psychicVeil"
  | "rendMind"
  | "arcaneWard"
  | "portent"
  | "greaterPortent"
  | "bladesong"
  | "illusorySelf"
  | "arrows"
  | "bolts"
  | "action"
  | "bonusAction"
  | "reaction";
export type ResourceRecoveryTrigger = "initiative" | "shortRest" | "longRest" | "turnStarted" | "turnEnded";
export type ResourceCost = {
  resource: ResourceId;
  amount: number;
};

export type AttackAction = {
  reachFeet?: number;
  ammunition?: string;
  weaponRanges?: Record<string, [number, number]>;
  id: string;
  name: string;
  ability: AbilityType;
  abilityLabel: string;
  damageDiceCount: number;
  damageDiceType: DiceType;
  damageDie: string;
  damageType: DamageType;
  damageTypeLabel: string;
  proficient: boolean;
  toHitBonus: number;
  damageBonus: number;
  activation: TimeEconomy;
  activationLabel: string;
  attackRange: AttackRangeType;
  attackRangeLabel: string;
  weaponCategory: WeaponCategory;
  weaponCategoryLabel: string;
  damageAbilityModifier: AttackDamageAbilityModifierMode;
  damageAbilityModifierLabel: string;
  flurryEligible?: boolean;
  bonusStrike?: boolean;
  readyEligible?: boolean;
  readyOptions?: { id: string; label: string }[];
  opportunityEligible?: boolean;
  opportunityOptions?: { id: string; label: string }[];
  attackKind: AttackKind;
  attackKindLabel: string;
  attackType: AttackActionType;
  activationInstances: number;
  attackTypeLabel: string;
  properties: WeaponProperty[];
  propertiesLabel?: string[];
  activeSpellConditions?: string[];
  mechanics?: FeatureMechanics;
  resourceCosts: ResourceCost[];
  weaponAttackOptions?: Array<{ id: string; label: string; damageDie?: string }>;
  available: boolean;
  unavailableReason?: string;
  requiresWieldedWeapon: boolean;
};

export type RollAction = {
  id: string;
  name: string;
  nameLabel: string;
  diceCount: number;
  diceType: DiceType;
  dice: string;
  modifier: RollModifierType;
  modifierAbility?: AbilityType;
  modifierAbilityLabel?: string;
  staticModifier: number;
  resolution: RollResolutionMode;
  description?: string;
  activation?: TimeEconomy;
  damageType?: DamageType;
  damageTypeLabel?: string;
  mechanics?: FeatureMechanics;
  resourceCosts: ResourceCost[];
};

export type AbilityScores = {
  strength: number;
  dexterity: number;
  constitution: number;
  intelligence: number;
  wisdom: number;
  charisma: number;
};

export type ProgressionChoice = {
  id: string;
  choiceType: ProgressionChoiceType;
  choiceTypeLabel: string;
  label: string;
  description: string;
  minimum: number;
  maximum: number;
  selected: string[];
  options: {
    value: string;
    label: string;
  }[];
  sourceClass?: string | null;
  sourceLevel?: number | null;
};

export type InspirationAward = {
  turnFeature?: string | null;
  id: string;
  sheetId: string;
  name: string;
  targets: { sheetId: string; name: string }[];
};

export type SaveChoice = {
  knockout?: boolean;
  abilities?: string[];
  id: string;
  sheetId: string;
  name: string;
  label: string;
  dc?: number | null;
};

export type InspirationChoice = {
  id: string;
  sheetId: string;
  label: string;
  dice: { sides: number; value: number; label: string }[];
};

export type RestGrantPrompt = {
  instructions?: string | null;
  id: string;
  sourceSheetId: string;
  sourceName: string;
  ownerPlayerKey: string;
  label: string;
  resource: string;
  maximumTargets: number;
  targets: { sheetId: string; name: string }[];
};

export type CharacterBuilderOption = {
  value: string;
  label: string;
};

export type CharacterBuilderOptions = {
  roomId: string;
  classes: CharacterBuilderOption[];
  races: CharacterBuilderOption[];
  backgrounds: CharacterBuilderOption[];
  abilityScoreMethods: CharacterBuilderOption[];
  standardArray: number[];
  pointBuyCosts: Record<string, number>;
  pointBuyPoints: number;
  backgroundDetails: Record<string, CharacterBuilderBackgroundDetail>;
  classDetails: Record<string, CharacterBuilderClassDetail>;
  toolDetails: Record<string, CharacterBuilderToolDetail>;
};

export type CharacterBuilderChoiceDetail = {
  minimum: number;
  maximum: number;
  options?: CharacterBuilderOption[];
};

export type CharacterBuilderWizardSpellChoices = {
  cantripsKnown: number;
  spellbookSpellsKnown: number;
  preparedSpellsKnown: number;
  cantrips: CharacterBuilderSpellOption[];
  spellbookSpells: CharacterBuilderSpellOption[];
  preparedSpells: CharacterBuilderSpellOption[];
};

export type CharacterBuilderClassDetail = {
  skillProficiencies: CharacterBuilderChoiceDetail;
  expertise: CharacterBuilderChoiceDetail;
  fightingStyles: CharacterBuilderChoiceDetail;
  wizardSpells: CharacterBuilderWizardSpellChoices;
};

export type CharacterBuilderBackgroundDetail = {
  abilityScores: CharacterBuilderOption[];
  skillProficiencies: CharacterBuilderOption[];
  toolOptions: CharacterBuilderOption[];
  equipmentChoices: CharacterBuilderOption[];
  magicInitiateSpellChoices?: CharacterBuilderMagicInitiateSpellChoices | null;
  originFeatTraining?: {
    label: string;
    count: number;
    options: CharacterBuilderOption[];
  } | null;
};

export type CharacterBuilderToolDetail = {
  category: string;
  ability: AbilityType;
  weightLb?: number | null;
  cost: string;
  utilizeActions: {
    description: string;
    dc: number;
  }[];
  craftOutputs: string[];
  hasVariants: boolean;
  variantParent?: string | null;
};

export type CharacterBuilderSpellOption = CharacterBuilderOption & {
  school: SpellSchool;
  level: number;
  castingTime: TimeEconomy;
  castingTimeLabel: string;
  range: string;
  duration: string;
  components: string[];
};

export type CharacterBuilderMagicInitiateSpellChoices = {
  abilities: AbilityType[];
  defaultAbility: AbilityType;
  spellList: string;
  cantripsKnown: number;
  firstLevelSpellsKnown: number;
  cantrips: CharacterBuilderSpellOption[];
  firstLevelSpells: CharacterBuilderSpellOption[];
};

export type CharacterBuilderDraft = {
  memberId: string;
  name: string;
  className: string;
  race: string;
  background: string;
  abilityScoreMethod: string;
  baseAbilityScores: AbilityScores;
  rolledAbilityScores: number[];
  backgroundAbilityIncreases: AbilityScores;
  toolProficiency?: string;
  equipmentChoice: string;
  magicInitiateSpells: string[];
  magicInitiateAbility?: AbilityType;
  originFeatTraining: string[];
  classSkillProficiencies: string[];
  classExpertise: string[];
  fightingStyle: string;
  wizardCantrips: string[];
  wizardSpellbookSpells: string[];
  wizardPreparedSpells: string[];
};

export type Circumstance = {
  test: D20TestType;
  mode: "advantage" | "disadvantage";
};

export type MovementAction = "dash" | "disengage";
export type MovementRate = { mode: "speed" | "burrow" | "climb" | "fly" | "swim"; feet: number };

export type CharacterSheet = {
  ammunitionFight?: string;
  ammunitionSpent?: Record<string, number>;
  specialSpeeds: MovementRate[];
  compulsoryDash: boolean;
  escapeSources: string[];
  escapeCast?: string;
  escapeNeedsDm?: boolean;
  traveled: boolean;
  dashes: MovementRate[];
  creatureSize?: string;
  movementSpent: number;
  cannotStand: boolean;
  flightLoss?: string | null;
  timedCasts?: { castId: string; name: string; rounds: number; recipients: string[]; blocked: boolean }[];
  delayedImpact?: { id: string; remaining: number; distance: number; liquid: boolean; reduction: number };
  descentRates?: number[];
  descent?: { worn: string[]; routeId: string; chosenRate?: number; reduction: number; condition?: ConditionType; rate: number; rounds: number; remaining: number; liquid: boolean };
  entryConditionAllowsReaction: boolean;
  heldSpell?: { melee?: boolean; rangeFeet: number; darts: boolean; id: string; trigger: string; level: number; limit: number; protection?: object | null } | null;
  readied: { id: string; trigger: string; response: "move" | "dash" | "dodge" | "disengage" | "attack" }[];
  disengaged: boolean;
  speedBonuses: { source: string; feet: number; active: boolean }[];
  surfaceSteps: ("vertical" | "liquid")[];
  jumpMultiplier: number;
  fixedJumps: { source: ResourceId; sourceLabel: string; distance: number; cost: number; available: boolean }[];
  passengerId?: string;
  travelingWith?: string;
  stepWind?: { focus: number; passenger: boolean };
  patientDefense?: { focus: number; free: string; focused: string };
  bonusMovementActions: MovementAction[];
  weaponBond?: {
    name: string; description: string; current?: string; weapon?: string;
    distance: number; minutes: number; forms: { key: string; name: string }[];
  };
  exchanges?: {key: string; label: string; activation: string; temporary: boolean}[];
  tableCasts?: {castBlock?: string; key: string; label: string; requirement: string; effect: string; slot?: number | null}[];
  circumstance?: Circumstance;
  id: string;
  tokenId: string;
  kind: TokenKind;
  name: string;
  owner: string;
  avatarUrl?: string;
  characterClass: {
    name: string;
    nameLabel: string;
    level: number;
  };
  classes: {
    name: string;
    nameLabel: string;
    level: number;
    subclassLabel?: string;
    subclass?: string;
    fightingStyleLabel?: string;
    fightingStyle?: string;
    fightingStyles?: string[];
    fightingStylesLabel?: string[];
  }[];
  race: string;
  background: string;
  alignment: string;
  proficiencyBonus: number;
  feyFearSources?: Record<string, boolean>;
  healingBlocked?: boolean;
  opportunityBlocked?: boolean;
  naturalSleep: boolean;
  knockoutResting?: boolean | null;
  knockoutRestSeconds?: number;
  deathSaves?: { successes: number; failures: number; stable: boolean; lastTurn?: string };
  hp: {
    current: number;
    max: number;
    temporary: number;
  };
  abilityScores: AbilityScores;
  abilityModifiers: AbilityScores;
  armorClass: number;
  dodging?: boolean;
  hitDefense?: ConditionType;
  criticalOnCloseHit?: boolean;
  attackNeedsDistance?: boolean;
  armorOptions?: { key: string; label: string; total: number }[];
  armorPreference?: string;
  challengeRating?: string;
  initiativeBonus: number;
  initiativeProficiency?: number;
  initiativeRefills?: { key: string; label: string }[];
  printedInitiative?: { modifier: number; score: number };
  speed: number;
  askBeforeSave?: boolean;
  savingThrows: {
    ability: AbilityType;
    proficient: boolean;
    modifier: number;
  }[];
  skills: {
    name: string;
    ability: AbilityType;
    proficiency: ProficiencyLevel;
    modifier: number;
    passive?: number | null;
  }[];
  checkTools: {
    id: string;
    name: string;
    trained: boolean;
    ability: AbilityType;
    requiresSample: boolean;
    tasks: {
      description: string;
      dc: number;
      inquiry?: boolean;
      work?: {subject: string; detail?: string; choices: string[]; requirement?: string; guidance?: string; sharedSet?: boolean; participant?: boolean; sleightChoices?: string[]};
    }[];
  }[];
  unaware: boolean;
  speechless: boolean;
  voiceBlocked: boolean;
  hiddenInvisible: boolean;
  hidden?: {dc:number; revision:string};
  bonusHide?: string;
  hideBehindLarger: boolean;
  passiveChecks: Record<string, number>;
  pendingChoices: ProgressionChoice[];
  spellDamageTraits: {
    damageType: DamageType;
    minimumDieResult: number;
    ignoresResistance: boolean;
    sourceLabel: string;
  }[];
  abilities: {
    id: string;
    name: string;
    source: string;
    activation: TimeEconomy;
    activationLabel: string;
    description: string;
    resourceId?: ResourceId;
    rollActions?: RollAction[];
    controls: EffectActionControl[];
    mechanics?: FeatureMechanics;
  }[];
  resources: {
    id: string;
    name: string;
    currentUses: number;
    maxUses: number;
    activation: TimeEconomy;
    activationLabel: string;
    description: string;
    rollActions?: RollAction[];
    source?: string;
    spellSlotLevel?: number;
    mechanics?: FeatureMechanics;
    resource: ResourceId;
    resourceLabel?: string;
    kind: ResourceKind;
    kindLabel: string;
    recoveries: {
      trigger: ResourceRecoveryTrigger;
      triggerLabel: string;
      amount?: number;
      restoreTo?: number;
    }[];
    key: {
      id: ResourceId;
      idLabel: string;
      kind: ResourceKind;
      kindLabel: string;
    };
    proactiveReroll?: {
      triggers: ("failedD20Test" | "minimumDamageDie")[];
      description: string;
    } | null;
    state: {
      resource: ResourceId;
      resourceLabel: string;
      current: number;
      maximum: number;
    };
  }[];
  features: {
    id: string;
    name: string;
    source: string;
    activation: TimeEconomy;
    activationLabel: string;
    description: string;
    rollActions?: RollAction[];
    mechanics?: FeatureMechanics;
  }[];
  handHolds?: { caster: string; name: string; startedAt: number; revision: number; dc: number }[];
  flurry?: { key: string; strike: number; total: number; focus: number };
  bonusStrike?: boolean;
  strikeDCs?: {strength: number; dexterity?: number};
  grapples?: { sourceId: string; targetId: string; dc: number }[];
  spellParts: { castKey: string; pactSlot: boolean; effectIndex: number; slotLevel: number; choiceIndex: number; remaining: number[] }[];
  spells: {
    id: string;
    castKey: string;
    castBlock?: string;
    movementSpell?: { openingDash: boolean; summary: string };
    repeatedAttack?: { moveFeet: number; laterTurnsOnly: boolean; optionalOpening: boolean; opening: string };
    conjuredWeapon?: { requirement: string; light: string };
    area?: { placement: string; strike: string; stormDice: number };
    canHold?: boolean;
    protection?: { extraTargets: number; immunity: string };
    quickened?: { key: string; resource: ResourceId; amount: number };
    name: string;
    nameLabel: string;
    source: string;
    sourceLabel: string;
    level: number;
    school: SpellSchool;
    schoolLabel: string;
    castingAbility: AbilityType;
    castingAbilityLabel: string;
    castingTime: TimeEconomy;
    castingTimeLabel: string;
    castingDuration?: SpellDuration;
    targeting: SpellTargeting;
    duration: SpellDuration;
    components: SpellComponent[];
    componentsLabel: string[];
    description: string;
    concentration: boolean;
    ritual: boolean;
    resourceId?: ResourceId;
    reset: RestType;
    resetLabel: string;
    mechanics?: FeatureMechanics;
    resourceCosts?: ResourceCost[];
    controls: SpellControlProjection;
  }[];
  spellbook: {
    id: string;
    name: string;
    nameLabel: string;
    source: string;
    sourceLabel: string;
    level: number;
    school: SpellSchool;
    schoolLabel: string;
    castingAbility: AbilityType;
    castingAbilityLabel: string;
    castingTime: TimeEconomy;
    castingTimeLabel: string;
    castingDuration?: SpellDuration;
    targeting: SpellTargeting;
    duration: SpellDuration;
    components: SpellComponent[];
    componentsLabel: string[];
    description: string;
    concentration: boolean;
    ritual: boolean;
    resourceId?: ResourceId;
    reset: RestType;
    resetLabel: string;
    mechanics?: FeatureMechanics;
    resourceCosts?: ResourceCost[];
  }[];
  proficiencies: string[];
  conditions: ConditionType[];
  burning?: string;
  fastHands: boolean;
  groundOil: {strongWind:boolean; heavyRain:boolean; id:string; revision:string; location:string; lit:boolean; inside:boolean; hit:boolean; canAdvance:boolean; anchor?:string; remaining:number}[];
  coating?: {revision: string; anchor: string; turns: number; label: string; damageType: string; bonus: number};
  intake?: { revision: string; days: number; foodless: number; malnutrition: number; dehydration: number;
    fed: boolean; hydrated: boolean; size: string };
  dailyNeeds?: Record<string, number>;
  travelChecks?: { terrain: string; revision: string; checks: Record<string, number> };
  loadOptions?: Record<string, { effective: string; carry: number; maximum: number; hoist: number }>;
  load?: { revision: string; pounds: number } & (
    { mode: "carry" | "drag" | "lift" | "push"; size: string } | { mode?: undefined; size?: undefined }
  );
  weather?: { revision: string; strongWind: boolean; sandstorm: boolean; fog: boolean; aloft: boolean; precipitation: "clear" | "rain" | "snow"; precipitationLabel: string };
  blinded: boolean;
  deafened: boolean;
  hearingPassive?: number;
  obscuredPassive?: number;
  ice?: { revision: string; present: boolean; entered?: string | null };
  temperature?: { revision: string; minutes: number; fahrenheit?: number | null };
  temperatureOptions?: { coldGear: Record<string, string>; heatPenalty: boolean; unknownArmor: boolean };
  exposure?: { revision: string; deep: number; frigid: number; immersed?: boolean };
  breathing?: { remaining: number; levels: number; revision: string };
  footwear?: {name:string; revision:string} | null;
  stowedFootwear?: {name:string; revision:string}[];
  underwater: boolean;
  exhaustionLevel: number;
  protections?: string[];
  temporaryOffer?: number;
  activeConcentration?: ActiveConcentrationStatus;
  ongoingEffects: ActiveOngoingEffect[];
  suppressedConditions: ConditionType[];
  creatureTypes: CreatureType[];
  creatureTypesLabel: string[];
  damageResistances: DamageType[];
  damageResistancesLabel: string[];
  damageVulnerabilities: DamageType[];
  damageVulnerabilitiesLabel: string[];
  damageImmunities: DamageType[];
  damageImmunitiesLabel: string[];
  attacks: AttackAction[];
  tradeOpen?: boolean;
  stock?: { id: string; name: string; price: string | null; use?: "consume" | "stabilize" | "knock" | null }[];
  equipment: {
    id: string;
    definitionId?: string;
    charges?: number;
    scrap?: {seconds:number; revision:string};
    lamp?: {seconds:number; lit:boolean; lowered:boolean; revision:string};
    inventoryManaged?: boolean;
    magicWeapon?: boolean;
    attunedTo?: string;
    name: string;
    equipped: boolean;
    quantity: number;
    weight: number;
    notes: string;
    itemType: EquipmentType;
    itemTypeLabel: string;
    slot: EquipmentSlot;
    slotLabel: string;
    validSlots: EquipmentSlot[];
    gripNote?: string;
    armorCategory?: ArmorCategory;
    armorCategoryLabel?: string;
    armorClass: number;
    armorClassBonus: number;
  }[];
  purse: {
    copper: number;
    silver: number;
    gold: number;
  };
};

export type ActiveOngoingEffect = {
  id: {
    resolutionSeed: number;
    effectNodeId: { path: number[] };
  };
  sourceLabel: string;
  effect: {
    endingConditions: Array<{ endingCondition: string }>;
  };
};

export type ActiveConcentrationStatus = {
  movementSpell?: { actions: MovementAction[]; remaining: number; level: number; startedAt: number };
  repeatedAttack?: { castKey: string; remaining: number; level: number; startedAt: number; revision: number; moveFeet: number; relocation: string;
    hand?: { maximum: number; current: number; cover: boolean; interposing: boolean; victim?: string; escapeDC: number };
    feyFear: Record<string, boolean>; castTurn?: string };
  conjuredWeapon?: { castKey: string; remaining: number; level: number; startedAt: number; present: boolean; revision: number };
  area?: { castKey: string; level: number; storm: boolean; remaining: number; startedAt: number; strikes: number };
  protection?: { targets: string[]; remaining: number; level: number; startedAt: number };
  ritualActionsLeft?: number;
  ritualTurn?: string;
  markedTargetId?: string;
  markHours?: number;
  markSeconds?: number;
  canMoveMark?: boolean;
  spellId: string;
  spellIdLabel: string;
  spellName: string;
};

export type RollPayload = {
  timedRounds?: number;
  areaStrike?: number;
  circumstance?: Circumstance;
  checkSkill?: string;
  checkTool?: string;
  toolAdvantage?: boolean;
  voluntarySaveFailure?: boolean;
  automaticCheckFailure?: boolean;
  automaticSaveFailure?: boolean;
  testSucceeded?: boolean;
  id: string;
  sheetId: string;
  tokenId: string;
  roller: string;
  source: {
    section: SheetSectionType;
    sectionLabel: string;
    sourceId: string;
    actionId: string;
  };
  sourceLabel: string;
  resolution: RollResolutionMode;
  label: string;
  iconUrl?: string;
  dice: number[];
  diceType: DiceType;
  die: string;
  modifier: number;
  modifierBreakdown: {
    source: string;
    value: number;
    description: string;
  }[];
  total: number;
  createdAt: number;
  advantageConditions?: ConditionType[];
  advantageConditionsLabel?: string[];
  disadvantageConditions?: ConditionType[];
  disadvantageConditionsLabel?: string[];
  disadvantageSources?: D20DisadvantageSource[];
  disadvantageSourcesLabel?: string[];
  sourceConditions?: ConditionType[];
  sourceConditionsLabel?: string[];
  damageType?: DamageType;
  damageTypeLabel?: string;
  damageComponents?: RollDamageComponent[];
  damageSavingThrow?: AbilityType;
  damageSavingThrowLabel?: string;
  damageSaveDc?: number;
  damageSaveOutcome?: SpellSaveOutcome;
  damageSaveOutcomeLabel?: string;
  damageSaveDisadvantageCreatureTypes?: CreatureType[];
  damageSaveDisadvantageCreatureTypesLabel?: string[];
  damageSaveForcedFailureCreatureTypes?: CreatureType[];
  damageSaveForcedFailureCreatureTypesLabel?: string[];
  targetCreatureTypes?: CreatureType[];
  targetCreatureTypesLabel?: string[];
  resourcesSpent?: {
    resource: ResourceId;
    resourceLabel: string;
    label: string;
    current: number;
    maximum: number;
    ownerSheetId?: string;
  }[];
  pendingEffect?: EffectNode;
  effectInputs?: {
    rolls: { effectNodeId: { path: number[] }; outcome: "success" | "failure" | "hit" | "miss" }[];
    amounts: { effectNodeId: { path: number[] }; amount: number }[];
  };
  criticalHit?: boolean;
  attackHit?: boolean;
  automaticMiss?: boolean;
  resolvedDamageIndices?: number[];
  reachFeet?: number;
  containsAttack?: boolean;
  d20TestType?: D20TestType;
  proactiveResource?: ResourceId;
  testDifficultyClass?: number;
  dieReplacements?: { original: number; replacement: number; sourceResource?: ResourceId; sourceResourceLabel?: string }[];
};

export type RollDamageComponent = {
  damageType: DamageType;
  damageTypeLabel: string;
  dice: number[];
  diceType: DiceType;
  diceTypeLabel: string;
  die: string;
  modifier: number;
  modifierBreakdown: {
    source: string;
    value: number;
    description: string;
  }[];
  total: number;
  effectNodeIds: { path: number[] }[];
  kind: "other" | "weaponDice";
  kindLabel: string;
};

export type RollResolution = {
  hitPointsLost?: number;
  id: string;
  roll: RollPayload;
  targetSheetId: string;
  targetTokenId: string;
  targetName: string;
  targetArmorClass: number;
  targetHp: {
    current: number;
    max: number;
    temporary: number;
  };
  targetConditions: ConditionType[];
  outcome: string;
  createdAt: number;
  responseRolls?: RollPayload[];
  concentrationUpdates?: {
    sheetId: string;
    activeConcentration?: ActiveConcentrationStatus;
  }[];
  sheetUpdates?: {
    dyingResult?: { progress?: CharacterSheet["deathSaves"]; dead: boolean; recovered: boolean };
    sheetId: string;
    tokenId: string;
    hp?: CharacterSheet["hp"];
    conditions?: ConditionType[];
    damageResistances?: DamageType[];
    damageVulnerabilities?: DamageType[];
    damageImmunities?: DamageType[];
    appliedEffects?: {
      effect: AppliedEffect;
      amount?: number;
    }[];
    scheduledEffects?: unknown[];
    ongoingEffects?: unknown[];
    suppressedConditions?: ConditionType[];
  }[];
};

export type ResolutionInterceptorPrompt = {
  id: string;
  interceptorType: string;
  interceptorTypeLabel: string;
  trigger: string;
  triggerLabel: string;
  sourceRoll: RollPayload;
  pendingRoll: RollPayload;
  targetSheetId: string;
  targetTokenId: string;
  targetName: string;
  ownerSheetId: string;
  ownerTokenId: string;
  ownerName: string;
  ownerPlayerKey: string;
  label: string;
  description: string;
  useLabel: string;
  declineLabel: string;
  createdAt: number;
  interaction: { activation?: TimeEconomy };
  interruptSlots?: { pact?: boolean; id: string; level: number; dc: number }[];
  choiceOptions?: { id: string; label: string }[];
  ignoredInterceptors: string[];
  responseRolls?: RollPayload[];
  continuation?: "resolveAgainstTarget" | "storeRoll";
};

export type RollLogEntry = {
  cardCleared?: boolean;
  id: string;
  entryType: RollLogEntryType;
  entryTypeLabel: string;
  createdAt: number;
  roll: RollPayload;
  resolution?: RollResolution;
};

export type ServerMessage =
  | { type: "hello"; playerId: string }
  | {
      type: "room_state";
      roomId: string;
      players: PlayerSummary[];
      tokens: Token[];
      fog: FogState;
      board: Board;
      boards: Board[];
      assets: Asset[];
      encounter?: EncounterState | null;
    }
  | { type: "token_updated"; token: Token }
  | { type: "token_deleted"; tokenId: string }
  | { type: "token_delete_failed"; reason: string }
  | { type: "fog_updated"; fog: FogState }
  | { type: "board_updated"; board: Board }
  | { type: "initiative_result"; initiatives: InitiativeResult[] }
  | { type: "roll_created"; roll: RollPayload; logEntry: RollLogEntry }
  | { type: "roll_resolved"; rollId: string; tokenId: string; preserveRoll?: boolean; resolution: RollResolution; logEntry: RollLogEntry }
  | { type: "resolution_prompt_created"; prompt: ResolutionInterceptorPrompt }
  | { type: "resolution_prompt_resolved"; promptId: string }
  | { type: "rest_prompts_updated"; prompts: RestGrantPrompt[] }
  | { type: "proactive_resource_prepared"; sheetId: string; resource: ResourceId | null }
  | { type: "sheet_state"; thinIce?: ThinIce; restTiming: RestTiming; shortRests: ShortRests; lastReview?: string | null; actionPolicy: ActionPolicy; proposals: Proposal[]; sheets: CharacterSheet[]; pendingRolls: RollPayload[]; pendingResolutionPrompts: ResolutionInterceptorPrompt[]; pendingRestPrompts: RestGrantPrompt[]; pendingSaveChoices: SaveChoice[]; pendingInspiration: InspirationChoice[]; inspirationAwards: InspirationAward[]; preparedProactiveResources: Record<string, ResourceId>; rollHistory: RollLogEntry[] }
  | { type: "roll_blocked"; logEntry: RollLogEntry }
  | { type: "roll_logged"; logEntry: RollLogEntry }
  | { type: "token_lock_denied"; tokenId: string; lockedBy?: string }
  | { type: "player_count"; count: number };

export type ActionPolicy = "automatic" | "approval" | "adjudication";
export type Proposal = {
  improvised?: { mode: "melee" | "throw" | "shoot" };
  ranges?: [number, number];
  reachFeet?: number;
  underwater?: boolean;
  distanceFeet?: number;
  id: string;
  actor: string;
  label: string;
  mode: "none" | "self" | "single" | "area" | "group";
  maximum?: number;
  targets: string[];
  intent: string;
  eligible: string[];
  attack: boolean;
  influence?: {target: string; dc: number; waits: string[]};
  reviewSight?: boolean;
};
