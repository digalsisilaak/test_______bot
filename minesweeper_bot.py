import asyncio
import logging
import os
from aiogram import Bot, Dispatcher, types
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.client.default import DefaultBotProperties
from dotenv import load_dotenv
from minesweeper import MinesweeperGame
from aiogram.filters import Command
from aiogram.types import BotCommand
from aiogram.methods import SetMyCommands
from aiogram.types.bot_command_scope_default import BotCommandScopeDefault

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

dp = Dispatcher()
bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

user_games = {}

@dp.message(CommandStart())
async def command_start_handler(message: types.Message) -> None:
    welcome_message = (
        "Привет! Я бот для игры в Сапер. Вот что я умею:\n\n"
        "/start - Это сообщение\n"
        "/minsw - Начать новую игру в Сапер\n\n"
    )
    await message.answer(welcome_message)

@dp.message(Command("minsw"))
async def command_newgame_handler(message: types.Message) -> None:
    game = MinesweeperGame(rows=8, cols=9, num_mines=10)
    user_games[message.from_user.id] = game
    keyboard, board_display = _render_board(game)
    await message.answer(f"✨ Начинаем новую игру в Сапер!\n\nСтатус: В игре. 🚀\n{board_display}", reply_markup=keyboard)

@dp.message(Command("debug"))
async def command_debug_handler(message: types.Message) -> None:
    user_id = message.from_user.id
    if user_id not in user_games:
        await message.answer("🤔 Начните новую игру, используя команду /start или /minsw, прежде чем включать режим отладки.")
        return

    game = user_games[user_id]
    debug_status = game.toggle_debug_mode()
    status_text = "включен" if debug_status else "выключен"

    keyboard, board_display = _render_board(game)
    await message.answer(f"Режим отладки: {status_text}.\n\nСтатус: В игре. 🚀\n{board_display}", reply_markup=keyboard)

@dp.callback_query(lambda c: c.data and c.data.startswith(("reveal_", "flag_")))
async def callback_handler(callback_query: types.CallbackQuery):
    await callback_query.answer() 

    user_id = callback_query.from_user.id
    if user_id not in user_games:
        await callback_query.answer("🤔 Начните игру, используя команду /minsw.", show_alert=True)
        return

    game = user_games[user_id]

    if game.game_over:
        await callback_query.answer("❌ Игра окончена! Начните новую игру, используя команду /minsw.", show_alert=True)
        return

    action, r_str, c_str = callback_query.data.split('_')
    r, c = int(r_str), int(c_str)

    if action == "reveal":
        initial_game_over_state = game.game_over
        if game.reveal(r, c):
            if game.game_over:
                restart_keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Начать новую игру 🔄", callback_data="newgame")]])

                if game.is_win:
                    await bot.edit_message_text(chat_id=callback_query.message.chat.id, message_id=callback_query.message.message_id, text="🎉 Вы победили! 🎉\n\nСтатус: Вы выиграли! 🥳\n" + _render_board_final(game), reply_markup=restart_keyboard)
                else:
                    await bot.edit_message_text(chat_id=callback_query.message.chat.id, message_id=callback_query.message.message_id, text="💥 Вы проиграли! 💥\n\nСтатус: Вы проиграли! 😭\n" + _render_board_final(game), reply_markup=restart_keyboard)
            else:
                keyboard, board_display = _render_board(game)
                await bot.edit_message_text(chat_id=callback_query.message.chat.id, message_id=callback_query.message.message_id, text=f"Статус: В игре. 🚀\n{board_display}", reply_markup=keyboard)
        elif game.game_over and not initial_game_over_state:
            restart_keyboard = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Начать новую игру 🔄", callback_data="newgame")]])
            await bot.edit_message_text(chat_id=callback_query.message.chat.id, message_id=callback_query.message.message_id, text="💥 Вы проиграли! 💥\n\nСтатус: Вы проиграли! 😭\n" + _render_board_final(game), reply_markup=restart_keyboard)
        else:
            await callback_query.answer("🚫 Нельзя открыть эту ячейку!", show_alert=True)
    elif action == "flag":
        game.flag(r, c)
        keyboard, board_display = _render_board(game)
        await bot.edit_message_text(chat_id=callback_query.message.chat.id, message_id=callback_query.message.message_id, text=f"Статус: В игре. 🚀\n{board_display}", reply_markup=keyboard)

@dp.callback_query(lambda c: c.data == "newgame")
async def newgame_callback_handler(callback_query: types.CallbackQuery):
    await callback_query.answer() 
    user_id = callback_query.from_user.id
    game = MinesweeperGame(rows=9, cols=9, num_mines=10)
    user_games[user_id] = game
    keyboard, board_display = _render_board(game)
    await bot.edit_message_text(chat_id=callback_query.message.chat.id, message_id=callback_query.message.message_id, text=f"✨ Начинаем новую игру в Сапер!\n\nСтатус: В игре. 🚀\n{board_display}", reply_markup=keyboard)

def _render_board(game: MinesweeperGame) -> tuple[InlineKeyboardMarkup, str]:
    keyboard_buttons = []
    board_display = ""
    for r in range(game.rows):
        row_buttons = []
        for c in range(game.cols):
            button_text = ""
            if game.revealed[r][c]:
                if game.board[r][c] == 'M':
                    button_text = "💣"
                elif game.board[r][c] == ' ':
                    button_text = "⬜️"
                else:
                    button_text = f"{game.board[r][c]}️"
                row_buttons.append(InlineKeyboardButton(text=button_text, callback_data="noop"))
            elif game.flags[r][c]:
                button_text = "🚩"
                row_buttons.append(InlineKeyboardButton(text=button_text, callback_data=f"flag_{r}_{c}"))
            else:
                if game.debug_mode and game.board[r][c] == 'M':
                    button_text = "💣"
                else:
                    button_text = "🟦"
                row_buttons.append(InlineKeyboardButton(text=button_text, callback_data=f"reveal_{r}_{c}"))
            board_display += button_text + " "
        keyboard_buttons.append(row_buttons)
        board_display += "\n"
    return InlineKeyboardMarkup(inline_keyboard=keyboard_buttons), board_display

def _render_board_final(game: MinesweeperGame) -> str:
    board_str = ""
    for r in range(game.rows):
        for c in range(game.cols):
            if game.board[r][c] == 'M':
                board_str += "💣 "
            elif game.flags[r][c]:
                board_str += "🚩 "
            elif game.revealed[r][c]:
                if game.board[r][c] == ' ':
                    board_str += "⬜️ "
                else:
                    board_str += f"{game.board[r][c]}️ "
            else:
                board_str += "🟦 "
        board_str += "\n"
    return board_str

async def set_default_commands(bot: Bot):
    commands = [
        BotCommand(command="start", description="Сапер"),
        BotCommand(command="minsw", description="Сапер"),
        BotCommand(command="debug", description="Включить/выключить режим отладки"),
    ]
    await bot(SetMyCommands(commands=commands, scope=BotCommandScopeDefault()))

async def main():
    await set_default_commands(bot)
    await dp.start_polling(bot)

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
