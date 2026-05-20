from passlib.context import CryptContext
import bcrypt


## 密码加密
def get_hash_password(password: str):
    """
    密码加密
    :param password: 输入的密码
    :return: 加密后的密码
    """
    password = password.encode("utf-8")[:72].decode("utf-8", "ignore")
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

## 验证密码
def verify_password(plain_password: str, hashed_password: str):
    """
    验证密码
    :param plain_password: 输入密码
    :param hashed_password: 加密密码
    :return: 密码是否相同 bool
    """
    # 同样做截取密码处理
    plain_password = plain_password.encode("utf-8")[:72].decode("utf-8", "ignore")

    # 用 bcrypt 验证  不能用pwd_context
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8")
    )