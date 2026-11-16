
from unittest.mock import MagicMock

from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate, UserPasswordChange
from app.services.user_service import UserService


# =========================
# Password Security
# =========================

def test_hash_password():
    password = "password123"

    hashed = UserService.hash_password(password)

    assert hashed != password
    assert "$" in hashed


def test_verify_password():
    password = "password123"
    hashed = UserService.hash_password(password)

    assert UserService.verify_password(password, hashed) is True


def test_verify_wrong_password():
    password = "password123"
    hashed = UserService.hash_password(password)

    assert UserService.verify_password("wrongpassword", hashed) is False


# =========================
# Create User
# =========================

def test_create_user():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    service.user_repository.get_by_email.return_value = None

    user_data = UserCreate(
        full_name="Test User",
        email="test@example.com",
        password="password123"
    )

    service.user_repository.create.side_effect = (
        lambda data: User(id=1, **data)
    )

    created_user = service.create_user(user_data)

    assert created_user.id == 1
    assert created_user.password_hash != user_data.password
    assert UserService.verify_password(
        user_data.password,
        created_user.password_hash
    ) is True

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(created_user)


def test_create_user_duplicate_email():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    existing_user = User(
        id=1,
        full_name="Existing User",
        email="test@example.com",
        password_hash="fake_hash"
    )

    service.user_repository.get_by_email.return_value = existing_user

    user_data = UserCreate(
        full_name="New User",
        email="test@example.com",
        password="password123"
    )

    try:
        service.create_user(user_data)
        assert False, "Expected ValueError"
    except ValueError as error:
        assert str(error) == "Email already exists"

    db.rollback.assert_called_once()


# =========================
# Get User
# =========================

def test_get_user_by_id():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    expected_user = User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        password_hash="fake_hash"
    )

    service.user_repository.get_by_id.return_value = expected_user

    result = service.get_user_by_id(1)

    assert result == expected_user


def test_get_user_by_id_not_found():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    service.user_repository.get_by_id.return_value = None

    try:
        service.get_user_by_id(99)
        assert False, "Expected ValueError"
    except ValueError as error:
        assert str(error) == "User not found"


def test_get_user_by_email():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    expected_user = User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        password_hash="fake_hash"
    )

    service.user_repository.get_by_email.return_value = expected_user

    result = service.get_user_by_email("test@example.com")

    assert result == expected_user


def test_get_user_by_email_not_found():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    service.user_repository.get_by_email.return_value = None

    try:
        service.get_user_by_email("unknown@example.com")
        assert False, "Expected ValueError"
    except ValueError as error:
        assert str(error) == "User not found"


# =========================
# Get All Users
# =========================

def test_get_all_users_platform_admin():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    admin = User(
        id=1,
        full_name="Admin",
        email="admin@example.com",
        password_hash="fake_hash",
        is_platform_admin=True
    )

    expected_users = [admin]
    service.user_repository.get_all.return_value = expected_users

    result = service.get_all_users(admin)

    assert result == expected_users


def test_get_all_users_not_admin():
    db = MagicMock()
    service = UserService(db)

    user = User(
        id=2,
        full_name="Normal User",
        email="user@example.com",
        password_hash="fake_hash",
        is_platform_admin=False
    )

    try:
        service.get_all_users(user)
        assert False, "Expected PermissionError"
    except PermissionError as error:
        assert str(error) == "Platform Admin access required"


# =========================
# Update User
# =========================

def test_update_user():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    existing_user = User(
        id=1,
        full_name="Old Name",
        email="test@example.com",
        password_hash="fake_hash"
    )

    service.get_user_by_id = MagicMock(return_value=existing_user)

    user_data = UserUpdate(full_name="Updated Name")

    updated_user = User(
        id=1,
        full_name="Updated Name",
        email="test@example.com",
        password_hash="fake_hash"
    )

    service.user_repository.update.return_value = updated_user

    result = service.update_user(
        user_id=1,
        user_data=user_data,
        actor=existing_user
    )

    assert result.full_name == "Updated Name"

    service.user_repository.update.assert_called_once_with(
        existing_user,
        {"full_name": "Updated Name"}
    )

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(updated_user)


def test_update_user_rollback():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    existing_user = User(
        id=1,
        full_name="Old Name",
        email="test@example.com",
        password_hash="fake_hash"
    )

    service.get_user_by_id = MagicMock(return_value=existing_user)

    user_data = UserUpdate(full_name="Updated Name")

    service.user_repository.update.side_effect = Exception("Database error")

    try:
        service.update_user(1, user_data, existing_user)
        assert False, "Expected Exception"
    except Exception as error:
        assert str(error) == "Database error"

    db.rollback.assert_called_once()


def test_update_user_permission_denied():
    db = MagicMock()
    service = UserService(db)

    existing_user = User(
        id=2,
        full_name="Other User",
        email="other@example.com",
        password_hash="fake_hash",
        is_platform_admin=False
    )

    actor = User(
        id=1,
        full_name="Actor",
        email="actor@example.com",
        password_hash="fake_hash",
        is_platform_admin=False
    )

    service.get_user_by_id = MagicMock(return_value=existing_user)

    try:
        service.update_user(2, UserUpdate(full_name="New Name"), actor)
        assert False, "Expected PermissionError"
    except PermissionError as error:
        assert str(error) == "You cannot update this account"


# =========================
# Change Password
# =========================

def test_change_password():
    db = MagicMock()
    service = UserService(db)

    user = User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        password_hash=UserService.hash_password("oldpassword")
    )

    service.get_user_by_id = MagicMock(return_value=user)

    password_data = UserPasswordChange(
        current_password="oldpassword",
        new_password="newpassword123"
    )

    result = service.change_password(1, password_data, user)

    assert result == user
    assert UserService.verify_password(
        "newpassword123",
        user.password_hash
    ) is True

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(user)


def test_change_password_rollback():
    db = MagicMock()
    service = UserService(db)

    user = User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        password_hash=UserService.hash_password("oldpassword")
    )

    service.get_user_by_id = MagicMock(return_value=user)

    password_data = UserPasswordChange(
        current_password="oldpassword",
        new_password="newpassword123"
    )

    db.commit.side_effect = Exception("Database error")

    try:
        service.change_password(1, password_data, user)
        assert False, "Expected Exception"
    except Exception as error:
        assert str(error) == "Database error"

    db.rollback.assert_called_once()


def test_change_password_permission_denied():
    db = MagicMock()
    service = UserService(db)

    user = User(
        id=2,
        full_name="Other User",
        email="other@example.com",
        password_hash=UserService.hash_password("oldpassword")
    )

    actor = User(
        id=1,
        full_name="Normal User",
        email="user@example.com",
        password_hash="fake_hash"
    )

    service.get_user_by_id = MagicMock(return_value=user)

    password_data = UserPasswordChange(
        current_password="oldpassword",
        new_password="newpassword123"
    )

    try:
        service.change_password(2, password_data, actor)
        assert False, "Expected PermissionError"
    except PermissionError as error:
        assert str(error) == "You can only change your own password"


def test_change_password_wrong_current_password():
    db = MagicMock()
    service = UserService(db)

    user = User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        password_hash=UserService.hash_password("oldpassword")
    )

    service.get_user_by_id = MagicMock(return_value=user)

    password_data = UserPasswordChange(
        current_password="wrongpassword",
        new_password="newpassword123"
    )

    try:
        service.change_password(1, password_data, user)
        assert False, "Expected ValueError"
    except ValueError as error:
        assert str(error) == "Current password is incorrect"


# =========================
# Deactivate User
# =========================

def test_deactivate_user():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    user = User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        password_hash="fake_hash",
        is_active=True
    )

    service.get_user_by_id = MagicMock(return_value=user)
    service.user_repository.deactivate.return_value = user

    result = service.deactivate_user(1, user)

    assert result == user

    service.user_repository.deactivate.assert_called_once_with(user)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(user)


def test_deactivate_user_already_inactive():
    db = MagicMock()
    service = UserService(db)

    user = User(
        id=1,
        full_name="Test User",
        email="test@example.com",
        password_hash="fake_hash",
        is_active=False
    )

    service.get_user_by_id = MagicMock(return_value=user)

    try:
        service.deactivate_user(1, user)
        assert False, "Expected ValueError"
    except ValueError as error:
        assert str(error) == "User account is already inactive"


def test_deactivate_user_by_admin():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    admin = User(
        id=1,
        full_name="Admin",
        email="admin@example.com",
        password_hash="fake_hash",
        is_platform_admin=True
    )

    user = User(
        id=2,
        full_name="Test User",
        email="test@example.com",
        password_hash="fake_hash",
        is_active=True
    )

    service.get_user_by_id = MagicMock(return_value=user)
    service.user_repository.deactivate.return_value = user

    result = service.deactivate_user(2, admin)

    assert result == user

    service.user_repository.deactivate.assert_called_once_with(user)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(user)


def test_deactivate_user_permission_denied():
    db = MagicMock()
    service = UserService(db)

    actor = User(
        id=1,
        full_name="Normal User",
        email="user@example.com",
        password_hash="fake_hash",
        is_platform_admin=False
    )

    user = User(
        id=2,
        full_name="Other User",
        email="other@example.com",
        password_hash="fake_hash",
        is_active=True
    )

    service.get_user_by_id = MagicMock(return_value=user)

    try:
        service.deactivate_user(2, actor)
        assert False, "Expected PermissionError"
    except PermissionError as error:
        assert str(error) == "You cannot deactivate this account"


# =========================
# Activate User
# =========================

def test_activate_user():
    db = MagicMock()
    service = UserService(db)
    service.user_repository = MagicMock()

    admin = User(
        id=1,
        full_name="Admin",
        email="admin@example.com",
        password_hash="fake_hash",
        is_platform_admin=True
    )

    user = User(
        id=2,
        full_name="Test User",
        email="test@example.com",
        password_hash="fake_hash",
        is_active=False
    )

    service.get_user_by_id = MagicMock(return_value=user)
    service.user_repository.activate.return_value = user

    result = service.activate_user(2, admin)

    assert result == user

    service.user_repository.activate.assert_called_once_with(user)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(user)


def test_activate_user_not_admin():
    db = MagicMock()
    service = UserService(db)

    user = User(
        id=1,
        full_name="Normal User",
        email="user@example.com",
        password_hash="fake_hash",
        is_platform_admin=False
    )

    try:
        service.activate_user(2, user)
        assert False, "Expected PermissionError"
    except PermissionError as error:
        assert str(error) == "Platform Admin access required"


def test_activate_user_already_active():
    db = MagicMock()
    service = UserService(db)

    admin = User(
        id=1,
        full_name="Admin",
        email="admin@example.com",
        password_hash="fake_hash",
        is_platform_admin=True
    )

    user = User(
        id=2,
        full_name="Test User",
        email="test@example.com",
        password_hash="fake_hash",
        is_active=True
    )

    service.get_user_by_id = MagicMock(return_value=user)

    try:
        service.activate_user(2, admin)
        assert False, "Expected ValueError"
    except ValueError as error:
        assert str(error) == "User account is already active"
