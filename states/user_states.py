from aiogram.fsm.state import State, StatesGroup


class OnboardingStates(StatesGroup):
    """Состояния онбординга"""
    waiting_for_nickname = State()


class PostStates(StatesGroup):
    """Состояния создания поста"""
    waiting_for_content = State()


class MessageStates(StatesGroup):
    """Состояния отправки анонимного сообщения"""
    waiting_for_content = State()
    waiting_for_recipient = State()
    waiting_for_reply = State()


class ProfileStates(StatesGroup):
    """Состояния профиля"""
    waiting_for_new_nickname = State()
