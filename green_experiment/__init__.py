from otree.api import *
import random


class C(BaseConstants):
    NAME_IN_URL = 'green_experiment'
    PLAYERS_PER_GROUP = None
    NUM_ROUNDS = 5

    PRODUCT_PAIRS = ['pair1', 'pair2', 'pair3', 'pair4', 'pair5']
    DIMENSIONS = ['emissions', 'energy', 'packaging', 'recyclability', 'water']

    VALENCE = ['positive', 'negative']
    CREDIBILITY = ['authority', 'rumor']

    PREMIUM_MAX = 50  # percent premium max (0–50%)


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    pass


class Player(BasePlayer):
    # randomized per round
    product_pair = models.StringField()
    dimension = models.StringField()
    valence = models.StringField()
    credibility = models.StringField()
    treated_product = models.StringField()
    treatment_assignment = models.StringField()
    attention_correct = models.BooleanField()


    # decisions
    choice = models.StringField(
        choices=[['A', 'Product A'], ['B', 'Product B']],
        widget=widgets.RadioSelect,
        label="Q1. Which product would you choose?"
    )

    pay_more = models.BooleanField(
        choices=[
            [False, "No, I would only choose it if both products have the same price."],
            [True, "Yes"],
        ],
        widget=widgets.RadioSelect,
        label="Q2. Are you willing to pay more for your chosen product than for the other product and still prefer it?"
    )

    # premium in percent (0–50)
    premium = models.FloatField(min=0, max=C.PREMIUM_MAX)

    # attention check (only asked in round 4)
    attention_product = models.StringField(
        choices=[['A', 'Product A'], ['B', 'Product B'], ['unsure', 'Not sure']],
        widget=widgets.RadioSelect,
        label="Q3. Which product had an environmental statement shown?"
    )

    attention_valence = models.StringField(
        choices=[
            ['positive', 'Positive (better for the environment)'],
            ['negative', 'Negative (worse for the environment)'],
            ['unsure', 'Not sure'],
        ],
        widget=widgets.RadioSelect,
        label="Q4. Was the environmental statement positive or negative?"
    )


def creating_session(subsession: Subsession):
    for p in subsession.get_players():

        # randomize sequences once per participant
        if subsession.round_number == 1:
            pair_seq = C.PRODUCT_PAIRS.copy()
            random.shuffle(pair_seq)
            p.participant.vars['pair_sequence'] = pair_seq

            dim_seq = C.DIMENSIONS.copy()
            random.shuffle(dim_seq)
            p.participant.vars['dimension_sequence'] = dim_seq

        idx = subsession.round_number - 1
        p.product_pair = p.participant.vars['pair_sequence'][idx]
        p.dimension = p.participant.vars['dimension_sequence'][idx]

        # randomize treatments every round
        p.valence = random.choice(C.VALENCE)
        p.credibility = random.choice(C.CREDIBILITY)
        p.treated_product = random.choice(['A', 'B'])

        p.treatment_assignment = f"{p.treated_product}_{p.valence}_{p.credibility}"


def info_text(dimension: str, valence: str, credibility: str, target: str) -> str:
    if credibility == 'authority':
        prefix = "The National Environmental Agency reports that "
    else:
        prefix = "People on social media say that "

    if dimension == 'emissions':
        metric = "emits 10% {dir} CO₂ than the average product in this category during production"
        dir_word = "less" if valence == 'positive' else "more"
    elif dimension == 'energy':
        metric = "uses 15% {dir} energy than the average product in this category during production"
        dir_word = "less" if valence == 'positive' else "more"
    elif dimension == 'packaging':
        metric = "uses 10% {dir} packaging material than the average product in this category"
        dir_word = "less" if valence == 'positive' else "more"
    elif dimension == 'recyclability':
        metric = "is made from materials that are 50% {dir} to recycle than the average product in this category"
        dir_word = "easier" if valence == 'positive' else "harder"
    elif dimension == 'water':
        metric = "requires 12% {dir} water to produce than the average product in this category"
        dir_word = "less" if valence == 'positive' else "more"
    else:
        metric = "has environmental impact that is 10% {dir} than the average product in this category"
        dir_word = "lower" if valence == 'positive' else "higher"

    return prefix + f"Product {target} " + metric.format(dir=dir_word) + "."


PAIR_PRODUCT_TYPE = {
    'pair1': "Two bottles of shampoo.",
    'pair2': "Two packs of ground coffee.",
    'pair3': "Two laundry detergents.",
    'pair4': "Two yogurt cups.",
    'pair5': "Two phone cases.",
}

PAIR_EQUALITY_CLAUSE = {
    'pair1': "same size, same scent, same price, and same brand",
    'pair2': "same weight, same roast, same price, and same brand",
    'pair3': "same volume, same price, and same brand",
    'pair4': "same flavor, same size, same price, and same brand",
    'pair5': "same material, same price, and same brand",
}


class Instructions(Page):
    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == 1

    @staticmethod
    def vars_for_template(player: Player):
        return dict(premium_max=C.PREMIUM_MAX)


class Decision(Page):
    form_model = 'player'

    @staticmethod
    def get_form_fields(player: Player):
        fields = ['choice', 'pay_more', 'premium']
        if player.round_number == 4:
            fields += ['attention_product', 'attention_valence']
        return fields

    @staticmethod
    def vars_for_template(player: Player):
        product_type_desc = PAIR_PRODUCT_TYPE.get(player.product_pair, "Two products.")
        equality = PAIR_EQUALITY_CLAUSE.get(player.product_pair, "same price and same brand")

        treated_sentence = info_text(player.dimension, player.valence, player.credibility, player.treated_product)

        def untreated_sentence(product_letter: str):
            return (
                f"Product {product_letter} is otherwise identical "
                f"({equality}). No additional environmental information is provided."
            )

        if player.treated_product == 'A':
            text_A = treated_sentence
            text_B = untreated_sentence('B')
        else:
            text_B = treated_sentence
            text_A = untreated_sentence('A')

        return dict(
            premium_max=C.PREMIUM_MAX,   # percent
            product_type_desc=product_type_desc,
            text_A=text_A,
            text_B=text_B,
            show_attn=(player.round_number == 4),
            dimension=player.dimension,
            credibility=player.credibility,
            valence=player.valence,
        )

    @staticmethod
    def error_message(player: Player, values):
        if values['pay_more'] is True and values.get('premium') is None:
            return "Please enter the maximum premium (%) you would still pay."
        if values['pay_more'] is False:
            player.premium = 0

    @staticmethod
    def before_next_page(player: Player, timeout_happened):
    # handle premium logic
        if player.pay_more is False:
            player.premium = 0

    # compute attention correctness only in round 4
        if player.round_number == 4:
             player.attention_correct = (
            player.attention_product == player.treated_product
            and player.attention_valence == player.valence
        )
        else:
            player.attention_correct = None




class Results(Page):
    @staticmethod
    def is_displayed(player: Player):
        return player.round_number == C.NUM_ROUNDS


page_sequence = [Instructions, Decision, Results]
