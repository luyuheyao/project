/* =========================================================
   共享单车管理系统数据库 - 高完整性版
   SQL Server / SSMS 可直接执行
   包含：建库、建表、约束、索引、触发器、存储过程、视图、测试数据
   ========================================================= */

USE master;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO

IF DB_ID(N'BikeSharingDB') IS NOT NULL
BEGIN
    ALTER DATABASE BikeSharingDB SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE BikeSharingDB;
END
GO

CREATE DATABASE BikeSharingDB;
GO

USE BikeSharingDB;
GO

SET ANSI_NULLS ON;
SET QUOTED_IDENTIFIER ON;
GO


/* =========================================================
   一、建表
   ========================================================= */


/* =========================
   1. 用户表 User
   ========================= */
CREATE TABLE [User] (
    user_id INT IDENTITY(1,1) PRIMARY KEY,
    username NVARCHAR(50) NOT NULL,
    phone VARCHAR(20) NOT NULL UNIQUE,
    password_hash VARCHAR(64) NOT NULL,
    balance DECIMAL(10,2) NOT NULL DEFAULT 0,
    register_time DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    user_status NVARCHAR(20) NOT NULL DEFAULT N'正常',

    CONSTRAINT CK_User_Name_NotBlank CHECK (LEN(LTRIM(RTRIM(username))) > 0),
    CONSTRAINT CK_User_Phone_Format CHECK (phone LIKE '1[3-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
    CONSTRAINT CK_User_PasswordHash CHECK (LEN(password_hash) = 64),
    CONSTRAINT CK_User_Balance CHECK (balance >= 0),
    CONSTRAINT CK_User_Status CHECK (user_status IN (N'正常', N'禁用'))
);
GO


/* =========================
   2. 停车点表 Station
   ========================= */
CREATE TABLE Station (
    station_id INT IDENTITY(1,1) PRIMARY KEY,
    station_name NVARCHAR(100) NOT NULL UNIQUE,
    location NVARCHAR(200) NOT NULL,
    capacity INT NOT NULL,
    current_bike_count INT NOT NULL DEFAULT 0,

    CONSTRAINT CK_Station_Name_NotBlank CHECK (LEN(LTRIM(RTRIM(station_name))) > 0),
    CONSTRAINT CK_Station_Location_NotBlank CHECK (LEN(LTRIM(RTRIM(location))) > 0),
    CONSTRAINT CK_Station_Capacity CHECK (capacity > 0),
    CONSTRAINT CK_Station_CurrentBikeCount
        CHECK (current_bike_count >= 0 AND current_bike_count <= capacity)
);
GO


/* =========================
   3. 管理员表 Admin
   ========================= */
CREATE TABLE [Admin] (
    admin_id INT IDENTITY(1,1) PRIMARY KEY,
    admin_name NVARCHAR(50) NOT NULL,
    phone VARCHAR(20) NOT NULL UNIQUE,
    password_hash VARCHAR(64) NOT NULL,
    role_name NVARCHAR(30) NOT NULL DEFAULT N'普通管理员',
    admin_status NVARCHAR(20) NOT NULL DEFAULT N'正常',

    CONSTRAINT CK_Admin_Name_NotBlank CHECK (LEN(LTRIM(RTRIM(admin_name))) > 0),
    CONSTRAINT CK_Admin_Phone_Format CHECK (phone LIKE '1[3-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]'),
    CONSTRAINT CK_Admin_PasswordHash CHECK (LEN(password_hash) = 64),
    CONSTRAINT CK_Admin_Role
        CHECK (role_name IN (N'普通管理员', N'系统管理员', N'维修管理员')),
    CONSTRAINT CK_Admin_Status
        CHECK (admin_status IN (N'正常', N'禁用'))
);
GO


/* =========================
   4. 单车表 Bike
   ========================= */
CREATE TABLE Bike (
    bike_id INT IDENTITY(1,1) PRIMARY KEY,
    bike_code VARCHAR(30) NOT NULL UNIQUE,
    status NVARCHAR(20) NOT NULL DEFAULT N'空闲',
    current_station_id INT NULL,
    purchase_date DATE NOT NULL DEFAULT CAST(GETDATE() AS DATE),

    CONSTRAINT CK_Bike_Code_NotBlank CHECK (LEN(LTRIM(RTRIM(bike_code))) > 0),
    CONSTRAINT CK_Bike_Status
        CHECK (status IN (N'空闲', N'使用中', N'维修中', N'报废')),
    CONSTRAINT CK_Bike_Status_Station
        CHECK (
            (status = N'空闲' AND current_station_id IS NOT NULL)
            OR
            (status = N'使用中' AND current_station_id IS NULL)
            OR
            (status IN (N'维修中', N'报废') AND current_station_id IS NULL)
        ),
    CONSTRAINT FK_Bike_Station
        FOREIGN KEY (current_station_id) REFERENCES Station(station_id)
);
GO


/* =========================
   5. 单车操作日志表 Bike_Operation_Log
   ========================= */
CREATE TABLE Bike_Operation_Log (
    operation_id INT IDENTITY(1,1) PRIMARY KEY,
    bike_id INT NOT NULL,
    admin_id INT NULL,
    operation_type NVARCHAR(20) NOT NULL,
    old_status NVARCHAR(20) NULL,
    new_status NVARCHAR(20) NOT NULL,
    old_station_id INT NULL,
    new_station_id INT NULL,
    operation_time DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    remark NVARCHAR(200) NULL,

    CONSTRAINT FK_BikeOperation_Bike
        FOREIGN KEY (bike_id) REFERENCES Bike(bike_id),
    CONSTRAINT FK_BikeOperation_Admin
        FOREIGN KEY (admin_id) REFERENCES [Admin](admin_id),
    CONSTRAINT FK_BikeOperation_OldStation
        FOREIGN KEY (old_station_id) REFERENCES Station(station_id),
    CONSTRAINT FK_BikeOperation_NewStation
        FOREIGN KEY (new_station_id) REFERENCES Station(station_id),
    CONSTRAINT CK_BikeOperation_Type
        CHECK (operation_type IN (N'购入', N'状态调整')),
    CONSTRAINT CK_BikeOperation_NewStatus
        CHECK (new_status IN (N'空闲', N'使用中', N'维修中', N'报废')),
    CONSTRAINT CK_BikeOperation_OldStatus
        CHECK (old_status IS NULL OR old_status IN (N'空闲', N'使用中', N'维修中', N'报废')),
    CONSTRAINT CK_BikeOperation_Remark_NotBlank
        CHECK (remark IS NULL OR LEN(LTRIM(RTRIM(remark))) > 0)
);
GO


/* =========================
   6. 收费规则表 Charge_Rule
   ========================= */
CREATE TABLE Charge_Rule (
    rule_id INT IDENTITY(1,1) PRIMARY KEY,
    rule_name NVARCHAR(50) NOT NULL UNIQUE,
    unit_minutes INT NOT NULL,
    unit_price DECIMAL(10,2) NOT NULL,
    free_minutes INT NOT NULL DEFAULT 0,
    daily_cap DECIMAL(10,2) NULL,
    effective_time DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    rule_status NVARCHAR(20) NOT NULL DEFAULT N'停用',
    description NVARCHAR(200) NULL,

    CONSTRAINT CK_ChargeRule_Name_NotBlank CHECK (LEN(LTRIM(RTRIM(rule_name))) > 0),
    CONSTRAINT CK_ChargeRule_UnitMinutes CHECK (unit_minutes > 0),
    CONSTRAINT CK_ChargeRule_UnitPrice CHECK (unit_price >= 0),
    CONSTRAINT CK_ChargeRule_FreeMinutes CHECK (free_minutes >= 0),
    CONSTRAINT CK_ChargeRule_DailyCap CHECK (daily_cap IS NULL OR daily_cap > 0),
    CONSTRAINT CK_ChargeRule_Status
        CHECK (rule_status IN (N'启用', N'停用')),
    CONSTRAINT CK_ChargeRule_Description_NotBlank
        CHECK (description IS NULL OR LEN(LTRIM(RTRIM(description))) > 0)
);
GO


/* =========================
   7. 骑行订单表 Ride_Order
   ========================= */
CREATE TABLE Ride_Order (
    order_id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT NOT NULL,
    bike_id INT NOT NULL,
    start_station_id INT NOT NULL,
    target_station_id INT NOT NULL,
    end_station_id INT NULL,
    cancel_reason NVARCHAR(200) NULL,
    start_time DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    end_time DATETIME2 NULL,
    duration_min INT NULL,
    cost DECIMAL(10,2) NULL,
    order_status NVARCHAR(20) NOT NULL DEFAULT N'进行中',

    CONSTRAINT FK_RideOrder_User
        FOREIGN KEY (user_id) REFERENCES [User](user_id),
    CONSTRAINT FK_RideOrder_Bike
        FOREIGN KEY (bike_id) REFERENCES Bike(bike_id),
    CONSTRAINT FK_RideOrder_StartStation
        FOREIGN KEY (start_station_id) REFERENCES Station(station_id),
    CONSTRAINT FK_RideOrder_TargetStation
        FOREIGN KEY (target_station_id) REFERENCES Station(station_id),
    CONSTRAINT FK_RideOrder_EndStation
        FOREIGN KEY (end_station_id) REFERENCES Station(station_id),
    CONSTRAINT CK_RideOrder_Time
        CHECK (end_time IS NULL OR end_time > start_time),
    CONSTRAINT CK_RideOrder_Duration
        CHECK (duration_min IS NULL OR duration_min >= 0),
    CONSTRAINT CK_RideOrder_Cost
        CHECK (cost IS NULL OR cost >= 0),
    CONSTRAINT CK_RideOrder_Status
        CHECK (order_status IN (N'进行中', N'已完成', N'已取消')),
    CONSTRAINT CK_RideOrder_CancelReason
        CHECK (cancel_reason IS NULL OR LEN(LTRIM(RTRIM(cancel_reason))) > 0),
    CONSTRAINT CK_RideOrder_Status_Field
        CHECK (
            (
                order_status = N'进行中'
                AND end_station_id IS NULL
                AND end_time IS NULL
                AND duration_min IS NULL
                AND cost IS NULL
                AND cancel_reason IS NULL
            )
            OR
            (
                order_status = N'已完成'
                AND end_station_id IS NOT NULL
                AND end_time IS NOT NULL
                AND duration_min IS NOT NULL
                AND cost IS NOT NULL
                AND cancel_reason IS NULL
            )
            OR
            (
                order_status = N'已取消'
                AND end_station_id IS NULL
                AND end_time IS NOT NULL
                AND duration_min IS NULL
                AND cost IS NULL
                AND cancel_reason IS NOT NULL
            )
        )
);
GO


/* =========================
   8. 用户反馈表 Feedback
   ========================= */
CREATE TABLE Feedback (
    feedback_id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT NOT NULL,
    order_id INT NULL,
    bike_id INT NULL,
    maintenance_id INT NULL,
    feedback_type NVARCHAR(30) NOT NULL,
    content NVARCHAR(300) NOT NULL,
    feedback_time DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    feedback_status NVARCHAR(20) NOT NULL DEFAULT N'待处理',
    admin_reply NVARCHAR(300) NULL,

    CONSTRAINT FK_Feedback_User
        FOREIGN KEY (user_id) REFERENCES [User](user_id),
    CONSTRAINT FK_Feedback_Order
        FOREIGN KEY (order_id) REFERENCES Ride_Order(order_id),
    CONSTRAINT FK_Feedback_Bike
        FOREIGN KEY (bike_id) REFERENCES Bike(bike_id),
    CONSTRAINT CK_Feedback_Type
        CHECK (feedback_type IN (N'车辆故障', N'扣费问题', N'停车点问题', N'其他问题')),
    CONSTRAINT CK_Feedback_Status
        CHECK (feedback_status IN (N'待处理', N'处理中', N'已处理')),
    CONSTRAINT CK_Feedback_Content_NotBlank
        CHECK (LEN(LTRIM(RTRIM(content))) > 0),
    CONSTRAINT CK_Feedback_Reply_NotBlank
        CHECK (admin_reply IS NULL OR LEN(LTRIM(RTRIM(admin_reply))) > 0),
    CONSTRAINT CK_Feedback_BikeFault
        CHECK (feedback_type <> N'车辆故障' OR bike_id IS NOT NULL)
);
GO


/* =========================
   9. 支付表 Payment
   ========================= */
CREATE TABLE Payment (
    payment_id INT IDENTITY(1,1) PRIMARY KEY,
    order_id INT NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    pay_time DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    pay_method NVARCHAR(20) NOT NULL,
    pay_status NVARCHAR(20) NOT NULL DEFAULT N'支付成功',
    refund_time DATETIME2 NULL,
    refund_reason NVARCHAR(200) NULL,

    CONSTRAINT FK_Payment_Order
        FOREIGN KEY (order_id) REFERENCES Ride_Order(order_id),
    CONSTRAINT CK_Payment_Amount CHECK (amount > 0),
    CONSTRAINT CK_Payment_Method
        CHECK (pay_method IN (N'余额', N'微信', N'支付宝')),
    CONSTRAINT CK_Payment_Status
        CHECK (pay_status IN (N'支付成功', N'支付失败', N'已退款')),
    CONSTRAINT CK_Payment_RefundReason
        CHECK (refund_reason IS NULL OR LEN(LTRIM(RTRIM(refund_reason))) > 0),
    CONSTRAINT CK_Payment_RefundField
        CHECK (
            (pay_status = N'已退款' AND refund_time IS NOT NULL AND refund_reason IS NOT NULL)
            OR
            (pay_status <> N'已退款' AND refund_time IS NULL AND refund_reason IS NULL)
        )
);
GO

CREATE UNIQUE INDEX UQ_Payment_Order_Success
ON Payment(order_id)
WHERE pay_status IN (N'支付成功', N'已退款');
GO


/* =========================
   10. 充值表 Recharge
   ========================= */
CREATE TABLE Recharge (
    recharge_id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    recharge_time DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    pay_method NVARCHAR(20) NOT NULL,
    recharge_status NVARCHAR(20) NOT NULL DEFAULT N'充值成功',

    CONSTRAINT FK_Recharge_User
        FOREIGN KEY (user_id) REFERENCES [User](user_id),
    CONSTRAINT CK_Recharge_Amount CHECK (amount > 0),
    CONSTRAINT CK_Recharge_Method
        CHECK (pay_method IN (N'微信', N'支付宝', N'银行卡')),
    CONSTRAINT CK_Recharge_Status
        CHECK (recharge_status IN (N'充值成功', N'充值失败'))
);
GO


/* =========================
   11. 余额流水表 Balance_Log
   ========================= */
CREATE TABLE Balance_Log (
    log_id INT IDENTITY(1,1) PRIMARY KEY,
    user_id INT NOT NULL,
    change_type NVARCHAR(20) NOT NULL,
    related_id INT NOT NULL,
    amount DECIMAL(10,2) NOT NULL,
    balance_after DECIMAL(10,2) NOT NULL,
    log_time DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    remark NVARCHAR(200) NULL,

    CONSTRAINT FK_BalanceLog_User
        FOREIGN KEY (user_id) REFERENCES [User](user_id),
    CONSTRAINT CK_BalanceLog_Type
        CHECK (change_type IN (N'充值', N'支付', N'退款', N'管理员加款')),
    CONSTRAINT CK_BalanceLog_Amount CHECK (amount <> 0),
    CONSTRAINT CK_BalanceLog_Balance CHECK (balance_after >= 0),
    CONSTRAINT CK_BalanceLog_Remark_NotBlank
        CHECK (remark IS NULL OR LEN(LTRIM(RTRIM(remark))) > 0)
);
GO


/* =========================
   12. 维修表 Maintenance
   ========================= */
CREATE TABLE Maintenance (
    maintenance_id INT IDENTITY(1,1) PRIMARY KEY,
    bike_id INT NOT NULL,
    admin_id INT NULL,
    feedback_id INT NULL,
    repair_station_id INT NULL,
    fault_desc NVARCHAR(300) NOT NULL,
    report_time DATETIME2 NOT NULL DEFAULT SYSDATETIME(),
    repair_time DATETIME2 NULL,
    repair_result NVARCHAR(300) NULL,
    maintenance_status NVARCHAR(20) NOT NULL DEFAULT N'待维修',
    cost DECIMAL(10,2) NOT NULL DEFAULT 0,

    CONSTRAINT FK_Maintenance_Bike
        FOREIGN KEY (bike_id) REFERENCES Bike(bike_id),
    CONSTRAINT FK_Maintenance_Admin
        FOREIGN KEY (admin_id) REFERENCES [Admin](admin_id),
    CONSTRAINT FK_Maintenance_Feedback
        FOREIGN KEY (feedback_id) REFERENCES Feedback(feedback_id),
    CONSTRAINT FK_Maintenance_RepairStation
        FOREIGN KEY (repair_station_id) REFERENCES Station(station_id),
    CONSTRAINT CK_Maintenance_Status
        CHECK (maintenance_status IN (N'待维修', N'维修中', N'已完成', N'无法维修')),
    CONSTRAINT CK_Maintenance_Fault_NotBlank CHECK (LEN(LTRIM(RTRIM(fault_desc))) > 0),
    CONSTRAINT CK_Maintenance_Result_NotBlank CHECK (repair_result IS NULL OR LEN(LTRIM(RTRIM(repair_result))) > 0),
    CONSTRAINT CK_Maintenance_Cost CHECK (cost >= 0),
    CONSTRAINT CK_Maintenance_Time
        CHECK (repair_time IS NULL OR repair_time >= report_time),
    CONSTRAINT CK_Maintenance_FinishFields
        CHECK (
            (
                maintenance_status IN (N'待维修', N'维修中')
                AND repair_time IS NULL
                AND repair_result IS NULL
                AND repair_station_id IS NULL
            )
            OR
            (
                maintenance_status IN (N'已完成', N'无法维修')
                AND repair_time IS NOT NULL
                AND repair_result IS NOT NULL
            )
        ),
    CONSTRAINT CK_Maintenance_StationRequired
        CHECK (
            maintenance_status <> N'已完成'
            OR repair_station_id IS NOT NULL
        )
);
GO

ALTER TABLE Feedback
ADD CONSTRAINT FK_Feedback_Maintenance
FOREIGN KEY (maintenance_id) REFERENCES Maintenance(maintenance_id);
GO


/* =========================================================
   二、索引
   ========================================================= */

CREATE INDEX IX_Bike_Status ON Bike(status);
CREATE INDEX IX_Bike_CurrentStation ON Bike(current_station_id);
CREATE INDEX IX_BikeOperation_Bike ON Bike_Operation_Log(bike_id);
CREATE INDEX IX_BikeOperation_Admin ON Bike_Operation_Log(admin_id);
CREATE INDEX IX_ChargeRule_Status ON Charge_Rule(rule_status, effective_time);

CREATE INDEX IX_RideOrder_User ON Ride_Order(user_id);
CREATE INDEX IX_RideOrder_Bike ON Ride_Order(bike_id);
CREATE INDEX IX_RideOrder_StartTime ON Ride_Order(start_time);
CREATE INDEX IX_RideOrder_Status ON Ride_Order(order_status);

CREATE INDEX IX_Feedback_User ON Feedback(user_id);
CREATE INDEX IX_Feedback_Status ON Feedback(feedback_status);
CREATE INDEX IX_Feedback_Maintenance ON Feedback(maintenance_id);

CREATE INDEX IX_Recharge_User ON Recharge(user_id);
CREATE INDEX IX_BalanceLog_User ON Balance_Log(user_id);
CREATE INDEX IX_Maintenance_Bike ON Maintenance(bike_id);
CREATE INDEX IX_Maintenance_Status ON Maintenance(maintenance_status);
GO


/* =========================================================
   三、业务唯一约束
   ========================================================= */

-- 一辆单车同一时间只能有一个进行中的订单
CREATE UNIQUE INDEX UQ_RideOrder_Bike_Ongoing
ON Ride_Order(bike_id)
WHERE order_status = N'进行中';
GO

-- 一个用户同一时间只能有一个进行中的订单
CREATE UNIQUE INDEX UQ_RideOrder_User_Ongoing
ON Ride_Order(user_id)
WHERE order_status = N'进行中';
GO

-- 同一辆车不能重复存在未完成维修记录
CREATE UNIQUE INDEX UQ_Maintenance_Bike_Active
ON Maintenance(bike_id)
WHERE maintenance_status IN (N'待维修', N'维修中');
GO

-- 同一时间只允许一条启用收费规则，避免计费口径不明确
CREATE UNIQUE INDEX UQ_ChargeRule_Active
ON Charge_Rule(rule_status)
WHERE rule_status = N'启用';
GO


/* =========================================================
   四、触发器
   ========================================================= */


/*
   触发器1：
   当单车的停车点或状态变化时，自动更新停车点当前车辆数
*/
CREATE TRIGGER TR_Bike_UpdateStationCount
ON Bike
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE S
    SET current_bike_count = (
        SELECT COUNT(*)
        FROM Bike B
        WHERE B.current_station_id = S.station_id
          AND B.status = N'空闲'
    )
    FROM Station S
    WHERE S.station_id IN (
        SELECT current_station_id FROM inserted WHERE current_station_id IS NOT NULL
        UNION
        SELECT current_station_id FROM deleted WHERE current_station_id IS NOT NULL
    );

    IF EXISTS (
        SELECT 1
        FROM Station S
        WHERE S.current_bike_count > S.capacity
    )
    BEGIN
        THROW 50010, N'停车点车辆数量超过容量。', 1;
    END;
END;
GO


/*
   触发器2：
   充值成功后，自动增加用户余额并写入余额流水
*/
CREATE TRIGGER TR_Recharge_AddBalance
ON Recharge
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @Changed TABLE (
        recharge_id INT PRIMARY KEY,
        user_id INT,
        amount DECIMAL(10,2),
        balance_after DECIMAL(10,2)
    );

    UPDATE U
    SET U.balance = U.balance + I.amount
    OUTPUT I.recharge_id, inserted.user_id, I.amount, inserted.balance
    INTO @Changed(recharge_id, user_id, amount, balance_after)
    FROM [User] U
    INNER JOIN inserted I ON U.user_id = I.user_id
    WHERE I.recharge_status = N'充值成功';

    INSERT INTO Balance_Log(user_id, change_type, related_id, amount, balance_after)
    SELECT user_id, N'充值', recharge_id, amount, balance_after
    FROM @Changed;
END;
GO


/*
   触发器3：
   支付成功后，如果支付方式是余额，自动扣除用户余额并写入余额流水
*/
CREATE TRIGGER TR_Payment_DeductBalance
ON Payment
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @Changed TABLE (
        payment_id INT PRIMARY KEY,
        user_id INT,
        amount DECIMAL(10,2),
        balance_after DECIMAL(10,2)
    );

    IF EXISTS (
        SELECT 1
        FROM inserted I
        INNER JOIN Ride_Order R ON I.order_id = R.order_id
        INNER JOIN [User] U ON R.user_id = U.user_id
        WHERE I.pay_method = N'余额'
          AND I.pay_status = N'支付成功'
          AND U.balance < I.amount
    )
    BEGIN
        THROW 50001, N'用户余额不足，无法完成余额支付。', 1;
    END;

    UPDATE U
    SET U.balance = U.balance - I.amount
    OUTPUT I.payment_id, inserted.user_id, -I.amount, inserted.balance
    INTO @Changed(payment_id, user_id, amount, balance_after)
    FROM [User] U
    INNER JOIN Ride_Order R ON U.user_id = R.user_id
    INNER JOIN inserted I ON R.order_id = I.order_id
    WHERE I.pay_method = N'余额'
      AND I.pay_status = N'支付成功';

    INSERT INTO Balance_Log(user_id, change_type, related_id, amount, balance_after)
    SELECT user_id, N'支付', payment_id, amount, balance_after
    FROM @Changed;
END;
GO


/*
   触发器4：
   限制支付金额必须等于订单费用，并且订单必须已完成
*/
CREATE TRIGGER TR_Payment_CheckOrder
ON Payment
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1
        FROM inserted I
        INNER JOIN Ride_Order R ON I.order_id = R.order_id
        WHERE R.order_status <> N'已完成'
           OR R.cost IS NULL
           OR I.amount <> R.cost
    )
    BEGIN
        THROW 50002, N'支付失败：订单未完成或支付金额与订单费用不一致。', 1;
    END;
END;
GO


/* =========================================================
   五、存储过程
   ========================================================= */


/*
   存储过程1：
   用户注册
*/
CREATE PROCEDURE usp_RegisterUser
    @username NVARCHAR(50),
    @phone VARCHAR(20),
    @password_hash VARCHAR(64)
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO [User](username, phone, password_hash)
    OUTPUT inserted.user_id, inserted.username, inserted.phone, inserted.balance, inserted.user_status
    VALUES(@username, @phone, @password_hash);
END;
GO


/*
   存储过程2：
   用户开始骑行，目的地为计划终点
*/
CREATE PROCEDURE usp_StartRide
    @user_id INT,
    @bike_id INT,
    @target_station_id INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @start_station_id INT;

    BEGIN TRANSACTION;

    IF NOT EXISTS (
        SELECT 1
        FROM [User]
        WHERE user_id = @user_id
          AND user_status = N'正常'
    )
    BEGIN
        THROW 51001, N'用户不存在或已被禁用。', 1;
    END;

    IF EXISTS (
        SELECT 1
        FROM Ride_Order
        WHERE user_id = @user_id
          AND order_status = N'进行中'
    )
    BEGIN
        THROW 51002, N'该用户已有进行中的订单，不能重复开锁。', 1;
    END;

    SELECT @start_station_id = current_station_id
    FROM Bike WITH (UPDLOCK, HOLDLOCK)
    WHERE bike_id = @bike_id
      AND status = N'空闲'
      AND current_station_id IS NOT NULL;

    IF @start_station_id IS NULL
    BEGIN
        THROW 51003, N'单车不存在或当前不可使用。', 1;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM Station
        WHERE station_id = @target_station_id
    )
    BEGIN
        THROW 51004, N'目的停车点不存在。', 1;
    END;

    INSERT INTO Ride_Order(
        user_id,
        bike_id,
        start_station_id,
        target_station_id,
        start_time,
        order_status
    )
    VALUES(
        @user_id,
        @bike_id,
        @start_station_id,
        @target_station_id,
        SYSDATETIME(),
        N'进行中'
    );

    UPDATE Bike
    SET status = N'使用中',
        current_station_id = NULL
    WHERE bike_id = @bike_id;

    COMMIT TRANSACTION;
END;
GO


/*
   存储过程3：
   用户取消进行中订单
*/
CREATE PROCEDURE usp_CancelRide
    @order_id INT,
    @cancel_reason NVARCHAR(200)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @bike_id INT;
    DECLARE @start_station_id INT;

    BEGIN TRANSACTION;

    SELECT
        @bike_id = bike_id,
        @start_station_id = start_station_id
    FROM Ride_Order WITH (UPDLOCK, HOLDLOCK)
    WHERE order_id = @order_id
      AND order_status = N'进行中';

    IF @bike_id IS NULL
    BEGIN
        THROW 51501, N'订单不存在或不是进行中状态。', 1;
    END;

    IF @cancel_reason IS NULL OR LEN(LTRIM(RTRIM(@cancel_reason))) = 0
    BEGIN
        THROW 51502, N'取消订单必须填写原因。', 1;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM Station WITH (UPDLOCK, HOLDLOCK)
        WHERE station_id = @start_station_id
          AND current_bike_count < capacity
    )
    BEGIN
        THROW 51503, N'起点停车点车位已满，不能取消并回滚车辆。', 1;
    END;

    UPDATE Ride_Order
    SET order_status = N'已取消',
        end_time =
            CASE
                WHEN SYSDATETIME() <= start_time THEN DATEADD(SECOND, 1, start_time)
                ELSE SYSDATETIME()
            END,
        cancel_reason = @cancel_reason
    WHERE order_id = @order_id;

    UPDATE Bike
    SET status = N'空闲',
        current_station_id = @start_station_id
    WHERE bike_id = @bike_id;

    COMMIT TRANSACTION;
END;
GO


/*
   存储过程4：
   用户结束骑行
   默认要求实际还车点等于计划目的地，确保用户选择的目的地具有业务约束意义
*/
CREATE PROCEDURE usp_FinishRide
    @order_id INT,
    @end_station_id INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @bike_id INT;
    DECLARE @start_time DATETIME2;
    DECLARE @target_station_id INT;
    DECLARE @end_time DATETIME2;
    DECLARE @duration_min INT;
    DECLARE @cost DECIMAL(10,2);
    DECLARE @billable_minutes INT;
    DECLARE @unit_minutes INT;
    DECLARE @unit_price DECIMAL(10,2);
    DECLARE @free_minutes INT;
    DECLARE @daily_cap DECIMAL(10,2);

    BEGIN TRANSACTION;

    SELECT
        @bike_id = bike_id,
        @start_time = start_time,
        @target_station_id = target_station_id
    FROM Ride_Order WITH (UPDLOCK, HOLDLOCK)
    WHERE order_id = @order_id
      AND order_status = N'进行中';

    IF @bike_id IS NULL
    BEGIN
        THROW 52001, N'订单不存在或不是进行中状态。', 1;
    END;

    IF @end_station_id <> @target_station_id
    BEGIN
        THROW 52003, N'实际还车点必须与用户选择的目的停车点一致。', 1;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM Station WITH (UPDLOCK, HOLDLOCK)
        WHERE station_id = @end_station_id
          AND current_bike_count < capacity
    )
    BEGIN
        THROW 52002, N'终点停车点不存在或车位已满。', 1;
    END;

    SET @end_time = SYSDATETIME();
    SET @duration_min = DATEDIFF(MINUTE, @start_time, @end_time);

    IF @duration_min < 1
        SET @duration_min = 1;

    SELECT TOP 1
        @unit_minutes = unit_minutes,
        @unit_price = unit_price,
        @free_minutes = free_minutes,
        @daily_cap = daily_cap
    FROM Charge_Rule
    WHERE rule_status = N'启用'
      AND effective_time <= @end_time
    ORDER BY effective_time DESC, rule_id DESC;

    IF @unit_minutes IS NULL
    BEGIN
        THROW 52004, N'当前没有启用的收费规则，无法完成结算。', 1;
    END;

    SET @billable_minutes = @duration_min - @free_minutes;
    IF @billable_minutes < 0
        SET @billable_minutes = 0;

    SET @cost = CEILING(@billable_minutes * 1.0 / @unit_minutes) * @unit_price;

    IF @daily_cap IS NOT NULL AND @cost > @daily_cap
        SET @cost = @daily_cap;

    UPDATE Ride_Order
    SET end_station_id = @end_station_id,
        end_time = @end_time,
        duration_min = @duration_min,
        cost = @cost,
        order_status = N'已完成'
    WHERE order_id = @order_id;

    UPDATE Bike
    SET status = N'空闲',
        current_station_id = @end_station_id
    WHERE bike_id = @bike_id;

    COMMIT TRANSACTION;
END;
GO


/*
   存储过程5：
   支付订单，可记录支付失败
*/
CREATE PROCEDURE usp_AddPayment
    @order_id INT,
    @pay_method NVARCHAR(20),
    @pay_status NVARCHAR(20) = N'支付成功'
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @amount DECIMAL(10,2);

    BEGIN TRANSACTION;

    SELECT @amount = cost
    FROM Ride_Order WITH (UPDLOCK, HOLDLOCK)
    WHERE order_id = @order_id
      AND order_status = N'已完成';

    IF @amount IS NULL
    BEGIN
        THROW 53001, N'订单不存在或尚未完成，不能支付。', 1;
    END;

    IF @pay_status NOT IN (N'支付成功', N'支付失败')
    BEGIN
        THROW 53003, N'新增支付记录只能为支付成功或支付失败。', 1;
    END;

    IF @pay_status = N'支付成功'
       AND EXISTS (
            SELECT 1
            FROM Payment
            WHERE order_id = @order_id
              AND pay_status IN (N'支付成功', N'已退款')
       )
    BEGIN
        THROW 53002, N'该订单已经支付，不能重复支付。', 1;
    END;

    INSERT INTO Payment(
        order_id,
        amount,
        pay_time,
        pay_method,
        pay_status
    )
    VALUES(
        @order_id,
        @amount,
        SYSDATETIME(),
        @pay_method,
        @pay_status
    );

    COMMIT TRANSACTION;
END;
GO


/*
   存储过程6：
   订单退款
*/
CREATE PROCEDURE usp_RefundPayment
    @payment_id INT,
    @refund_reason NVARCHAR(200)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @user_id INT;
    DECLARE @amount DECIMAL(10,2);
    DECLARE @pay_method NVARCHAR(20);

    BEGIN TRANSACTION;

    SELECT
        @user_id = R.user_id,
        @amount = P.amount,
        @pay_method = P.pay_method
    FROM Payment P WITH (UPDLOCK, HOLDLOCK)
    INNER JOIN Ride_Order R ON P.order_id = R.order_id
    WHERE P.payment_id = @payment_id
      AND P.pay_status = N'支付成功';

    IF @user_id IS NULL
    BEGIN
        THROW 53501, N'支付记录不存在或不是支付成功状态，不能退款。', 1;
    END;

    IF @refund_reason IS NULL OR LEN(LTRIM(RTRIM(@refund_reason))) = 0
    BEGIN
        THROW 53502, N'退款必须填写原因。', 1;
    END;

    UPDATE Payment
    SET pay_status = N'已退款',
        refund_time = SYSDATETIME(),
        refund_reason = @refund_reason
    WHERE payment_id = @payment_id;

    IF @pay_method = N'余额'
    BEGIN
        UPDATE [User]
        SET balance = balance + @amount
        WHERE user_id = @user_id;

        INSERT INTO Balance_Log(user_id, change_type, related_id, amount, balance_after)
        SELECT user_id, N'退款', @payment_id, @amount, balance
        FROM [User]
        WHERE user_id = @user_id;
    END;

    COMMIT TRANSACTION;
END;
GO


/*
   存储过程7：
   用户充值
*/
CREATE PROCEDURE usp_AddRecharge
    @user_id INT,
    @amount DECIMAL(10,2),
    @pay_method NVARCHAR(20),
    @recharge_status NVARCHAR(20) = N'充值成功'
AS
BEGIN
    SET NOCOUNT ON;

    IF NOT EXISTS (
        SELECT 1
        FROM [User]
        WHERE user_id = @user_id
          AND user_status = N'正常'
    )
    BEGIN
        THROW 54001, N'用户不存在或已被禁用。', 1;
    END;

    INSERT INTO Recharge(
        user_id,
        amount,
        recharge_time,
        pay_method,
        recharge_status
    )
    VALUES(
        @user_id,
        @amount,
        SYSDATETIME(),
        @pay_method,
        @recharge_status
    );
END;
GO


/*
   存储过程8：
   管理员给用户加款，直接更新余额并写入余额流水
*/
CREATE PROCEDURE usp_AdminAddBalance
    @admin_id INT,
    @user_id INT,
    @amount DECIMAL(10,2),
    @reason NVARCHAR(200)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    BEGIN TRANSACTION;

    IF NOT EXISTS (
        SELECT 1
        FROM [Admin]
        WHERE admin_id = @admin_id
          AND admin_status = N'正常'
    )
    BEGIN
        THROW 54201, N'管理员不存在或已被禁用。', 1;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM [User]
        WHERE user_id = @user_id
          AND user_status = N'正常'
    )
    BEGIN
        THROW 54202, N'用户不存在或已被禁用。', 1;
    END;

    IF @amount <= 0
    BEGIN
        THROW 54203, N'管理员加款金额必须大于0。', 1;
    END;

    IF @reason IS NULL OR LEN(LTRIM(RTRIM(@reason))) = 0
    BEGIN
        THROW 54204, N'管理员加款必须填写原因。', 1;
    END;

    UPDATE [User]
    SET balance = balance + @amount
    WHERE user_id = @user_id;

    INSERT INTO Balance_Log(user_id, change_type, related_id, amount, balance_after, remark)
    SELECT user_id, N'管理员加款', @admin_id, @amount, balance, @reason
    FROM [User]
    WHERE user_id = @user_id;

    COMMIT TRANSACTION;
END;
GO


/*
   存储过程9：
   管理员购入新单车并放入指定停车点
*/
CREATE PROCEDURE usp_AddBike
    @bike_code VARCHAR(30),
    @station_id INT,
    @purchase_date DATE = NULL,
    @admin_id INT = NULL,
    @remark NVARCHAR(200) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @bike_id INT;
    DECLARE @actual_purchase_date DATE;

    BEGIN TRANSACTION;

    IF @admin_id IS NOT NULL
       AND NOT EXISTS (
            SELECT 1
            FROM [Admin]
            WHERE admin_id = @admin_id
              AND admin_status = N'正常'
       )
    BEGIN
        THROW 54301, N'管理员不存在或已被禁用。', 1;
    END;

    IF @bike_code IS NULL OR LEN(LTRIM(RTRIM(@bike_code))) = 0
    BEGIN
        THROW 54302, N'车辆编号不能为空。', 1;
    END;

    IF EXISTS (SELECT 1 FROM Bike WHERE bike_code = @bike_code)
    BEGIN
        THROW 54303, N'车辆编号已存在，不能重复购入。', 1;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM Station WITH (UPDLOCK, HOLDLOCK)
        WHERE station_id = @station_id
          AND current_bike_count < capacity
    )
    BEGIN
        THROW 54304, N'指定停车点不存在或车位已满。', 1;
    END;

    SET @actual_purchase_date = ISNULL(@purchase_date, CAST(GETDATE() AS DATE));

    INSERT INTO Bike(bike_code, status, current_station_id, purchase_date)
    VALUES(@bike_code, N'空闲', @station_id, @actual_purchase_date);

    SET @bike_id = SCOPE_IDENTITY();

    INSERT INTO Bike_Operation_Log(
        bike_id,
        admin_id,
        operation_type,
        old_status,
        new_status,
        old_station_id,
        new_station_id,
        remark
    )
    VALUES(
        @bike_id,
        @admin_id,
        N'购入',
        NULL,
        N'空闲',
        NULL,
        @station_id,
        @remark
    );

    COMMIT TRANSACTION;
END;
GO


/*
   存储过程10：
   管理员调整单车状态
*/
CREATE PROCEDURE usp_UpdateBikeStatus
    @bike_id INT,
    @new_status NVARCHAR(20),
    @station_id INT = NULL,
    @admin_id INT = NULL,
    @remark NVARCHAR(200) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @old_status NVARCHAR(20);
    DECLARE @old_station_id INT;
    DECLARE @new_station_id INT;

    BEGIN TRANSACTION;

    IF @admin_id IS NOT NULL
       AND NOT EXISTS (
            SELECT 1
            FROM [Admin]
            WHERE admin_id = @admin_id
              AND admin_status = N'正常'
       )
    BEGIN
        THROW 54401, N'管理员不存在或已被禁用。', 1;
    END;

    SELECT
        @old_status = status,
        @old_station_id = current_station_id
    FROM Bike WITH (UPDLOCK, HOLDLOCK)
    WHERE bike_id = @bike_id;

    IF @old_status IS NULL
    BEGIN
        THROW 54402, N'单车不存在。', 1;
    END;

    IF @old_status = N'使用中'
       AND EXISTS (
            SELECT 1
            FROM Ride_Order
            WHERE bike_id = @bike_id
              AND order_status = N'进行中'
       )
    BEGIN
        THROW 54403, N'单车存在进行中订单，不能由管理员直接调整状态。', 1;
    END;

    IF @new_status <> N'维修中'
       AND EXISTS (
            SELECT 1
            FROM Maintenance
            WHERE bike_id = @bike_id
              AND maintenance_status IN (N'待维修', N'维修中')
       )
    BEGIN
        THROW 54406, N'单车存在未完成维修记录，必须先在维修模块完成处理。', 1;
    END;

    IF @new_status NOT IN (N'空闲', N'维修中', N'报废')
    BEGIN
        THROW 54404, N'管理员只能将单车调整为空闲、维修中或报废。', 1;
    END;

    IF @new_status = N'空闲'
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM Station WITH (UPDLOCK, HOLDLOCK)
            WHERE station_id = @station_id
              AND (
                    current_bike_count < capacity
                    OR (@old_status = N'空闲' AND @old_station_id = @station_id)
                  )
        )
        BEGIN
            THROW 54405, N'调整为空闲时必须选择存在且未满的停车点。', 1;
        END;

        SET @new_station_id = @station_id;
    END
    ELSE
    BEGIN
        SET @new_station_id = NULL;
    END;

    UPDATE Bike
    SET status = @new_status,
        current_station_id = @new_station_id
    WHERE bike_id = @bike_id;

    IF @new_status = N'维修中'
       AND NOT EXISTS (
            SELECT 1
            FROM Maintenance
            WHERE bike_id = @bike_id
              AND maintenance_status IN (N'待维修', N'维修中')
       )
    BEGIN
        INSERT INTO Maintenance(
            bike_id,
            admin_id,
            feedback_id,
            fault_desc,
            report_time,
            maintenance_status,
            cost
        )
        VALUES(
            @bike_id,
            @admin_id,
            NULL,
            ISNULL(NULLIF(LTRIM(RTRIM(@remark)), N''), N'管理员手动标记维修'),
            SYSDATETIME(),
            N'待维修',
            0
        );
    END;

    INSERT INTO Bike_Operation_Log(
        bike_id,
        admin_id,
        operation_type,
        old_status,
        new_status,
        old_station_id,
        new_station_id,
        remark
    )
    VALUES(
        @bike_id,
        @admin_id,
        N'状态调整',
        @old_status,
        @new_status,
        @old_station_id,
        @new_station_id,
        @remark
    );

    COMMIT TRANSACTION;
END;
GO


/*
   存储过程11：
   管理员处理用户反馈，写入处理备注
*/
CREATE PROCEDURE usp_HandleFeedback
    @feedback_id INT,
    @admin_id INT,
    @admin_reply NVARCHAR(300),
    @feedback_status NVARCHAR(20) = N'已处理'
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    IF @feedback_status NOT IN (N'待处理', N'处理中', N'已处理')
    BEGIN
        THROW 57001, N'反馈状态不合法。', 1;
    END;

    IF @admin_reply IS NULL OR LEN(LTRIM(RTRIM(@admin_reply))) = 0
    BEGIN
        THROW 57002, N'处理备注不能为空。', 1;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM [Admin]
        WHERE admin_id = @admin_id
          AND admin_status = N'正常'
    )
    BEGIN
        THROW 57003, N'管理员不存在或已被禁用。', 1;
    END;

    IF NOT EXISTS (
        SELECT 1
        FROM Feedback
        WHERE feedback_id = @feedback_id
    )
    BEGIN
        THROW 57004, N'反馈记录不存在。', 1;
    END;

    UPDATE Feedback
    SET feedback_status = @feedback_status,
        admin_reply = @admin_reply
    OUTPUT inserted.*
    WHERE feedback_id = @feedback_id;
END;
GO


/*
   存储过程12：
   上报维修
*/
CREATE PROCEDURE usp_ReportMaintenance
    @bike_id INT,
    @admin_id INT = NULL,
    @fault_desc NVARCHAR(300),
    @feedback_id INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    BEGIN TRANSACTION;

    IF NOT EXISTS (
        SELECT 1
        FROM Bike WITH (UPDLOCK, HOLDLOCK)
        WHERE bike_id = @bike_id
          AND status = N'空闲'
          AND current_station_id IS NOT NULL
    )
    BEGIN
        THROW 55001, N'单车不存在或当前不在可报修的空闲状态。', 1;
    END;

    IF @admin_id IS NOT NULL
       AND NOT EXISTS (
            SELECT 1
            FROM [Admin]
            WHERE admin_id = @admin_id
              AND admin_status = N'正常'
       )
    BEGIN
        THROW 55002, N'管理员不存在或已被禁用。', 1;
    END;

    INSERT INTO Maintenance(
        bike_id,
        admin_id,
        feedback_id,
        fault_desc,
        report_time,
        maintenance_status,
        cost
    )
    VALUES(
        @bike_id,
        @admin_id,
        @feedback_id,
        @fault_desc,
        SYSDATETIME(),
        N'待维修',
        0
    );

    UPDATE Bike
    SET status = N'维修中',
        current_station_id = NULL
    WHERE bike_id = @bike_id;

    COMMIT TRANSACTION;
END;
GO


/*
   存储过程13：
   提交反馈，车辆故障反馈会自动生成维修记录并建立关联
*/
CREATE PROCEDURE usp_CreateFeedback
    @user_id INT,
    @order_id INT = NULL,
    @bike_id INT = NULL,
    @feedback_type NVARCHAR(30),
    @content NVARCHAR(300)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @feedback_id INT;
    DECLARE @maintenance_id INT;

    BEGIN TRANSACTION;

    IF NOT EXISTS (
        SELECT 1
        FROM [User]
        WHERE user_id = @user_id
          AND user_status = N'正常'
    )
    BEGIN
        THROW 54501, N'用户不存在或已被禁用。', 1;
    END;

    IF @order_id IS NOT NULL
       AND NOT EXISTS (
            SELECT 1
            FROM Ride_Order
            WHERE order_id = @order_id
              AND user_id = @user_id
       )
    BEGIN
        THROW 54502, N'反馈关联订单不存在或不属于该用户。', 1;
    END;

    IF @bike_id IS NOT NULL
       AND NOT EXISTS (
            SELECT 1
            FROM Bike
            WHERE bike_id = @bike_id
       )
    BEGIN
        THROW 54503, N'反馈关联车辆不存在。', 1;
    END;

    INSERT INTO Feedback(user_id, order_id, bike_id, feedback_type, content)
    VALUES(@user_id, @order_id, @bike_id, @feedback_type, @content);

    SET @feedback_id = SCOPE_IDENTITY();

    IF @feedback_type = N'车辆故障'
    BEGIN
        EXEC usp_ReportMaintenance
            @bike_id = @bike_id,
            @admin_id = NULL,
            @fault_desc = @content,
            @feedback_id = @feedback_id;

        SELECT @maintenance_id = maintenance_id
        FROM Maintenance
        WHERE feedback_id = @feedback_id;

        UPDATE Feedback
        SET maintenance_id = @maintenance_id,
            feedback_status = N'处理中'
        WHERE feedback_id = @feedback_id;
    END;

    SELECT * FROM Feedback WHERE feedback_id = @feedback_id;

    COMMIT TRANSACTION;
END;
GO


/*
   存储过程14：
   完成维修
*/
CREATE PROCEDURE usp_FinishMaintenance
    @maintenance_id INT,
    @repair_result NVARCHAR(300),
    @cost DECIMAL(10,2),
    @new_bike_status NVARCHAR(20),
    @repair_station_id INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @bike_id INT;
    DECLARE @feedback_id INT;

    BEGIN TRANSACTION;

    SELECT
        @bike_id = bike_id,
        @feedback_id = feedback_id
    FROM Maintenance WITH (UPDLOCK, HOLDLOCK)
    WHERE maintenance_id = @maintenance_id
      AND maintenance_status IN (N'待维修', N'维修中');

    IF @bike_id IS NULL
    BEGIN
        THROW 56001, N'维修记录不存在或已处理完成。', 1;
    END;

    IF @new_bike_status NOT IN (N'空闲', N'报废')
    BEGIN
        THROW 56002, N'维修完成后，单车状态只能为“空闲”或“报废”。', 1;
    END;

    IF @new_bike_status = N'空闲'
       AND NOT EXISTS (
            SELECT 1
            FROM Station WITH (UPDLOCK, HOLDLOCK)
            WHERE station_id = @repair_station_id
              AND current_bike_count < capacity
       )
    BEGIN
        THROW 56003, N'维修完成为“空闲”时必须指定存在且未满的停车点。', 1;
    END;

    UPDATE Maintenance
    SET repair_time = SYSDATETIME(),
        repair_result = @repair_result,
        maintenance_status =
            CASE
                WHEN @new_bike_status = N'报废' THEN N'无法维修'
                ELSE N'已完成'
            END,
        cost = @cost,
        repair_station_id = CASE WHEN @new_bike_status = N'空闲' THEN @repair_station_id ELSE NULL END
    WHERE maintenance_id = @maintenance_id;

    UPDATE Bike
    SET status = @new_bike_status,
        current_station_id = CASE WHEN @new_bike_status = N'空闲' THEN @repair_station_id ELSE NULL END
    WHERE bike_id = @bike_id;

    IF @feedback_id IS NOT NULL
    BEGIN
        UPDATE Feedback
        SET feedback_status = N'已处理',
            admin_reply = @repair_result
        WHERE feedback_id = @feedback_id;
    END;

    COMMIT TRANSACTION;
END;
GO


/* =========================================================
   六、视图
   ========================================================= */


CREATE VIEW V_BikeStatus
AS
SELECT
    B.bike_id,
    B.bike_code,
    B.status,
    S.station_name,
    S.location,
    B.purchase_date
FROM Bike B
LEFT JOIN Station S ON B.current_station_id = S.station_id;
GO


CREATE VIEW V_UserRideOrder
AS
SELECT
    R.order_id,
    U.username,
    U.phone,
    B.bike_code,
    SS.station_name AS start_station,
    TS.station_name AS target_station,
    ES.station_name AS end_station,
    R.cancel_reason,
    R.start_time,
    R.end_time,
    R.duration_min,
    R.cost,
    R.order_status
FROM Ride_Order R
INNER JOIN [User] U ON R.user_id = U.user_id
INNER JOIN Bike B ON R.bike_id = B.bike_id
INNER JOIN Station SS ON R.start_station_id = SS.station_id
INNER JOIN Station TS ON R.target_station_id = TS.station_id
LEFT JOIN Station ES ON R.end_station_id = ES.station_id;
GO


CREATE VIEW V_StationBikeCount
AS
SELECT
    S.station_id,
    S.station_name,
    S.location,
    S.capacity,
    S.current_bike_count,
    COUNT(B.bike_id) AS actual_bike_count,
    S.capacity - S.current_bike_count AS available_slots,
    CASE
        WHEN S.current_bike_count = COUNT(B.bike_id) THEN N'一致'
        ELSE N'不一致'
    END AS count_check_result
FROM Station S
LEFT JOIN Bike B
    ON S.station_id = B.current_station_id
   AND B.status = N'空闲'
GROUP BY
    S.station_id,
    S.station_name,
    S.location,
    S.capacity,
    S.current_bike_count;
GO


CREATE VIEW V_UserCostSummary
AS
SELECT
    U.user_id,
    U.username,
    U.phone,
    U.balance,
    COUNT(R.order_id) AS total_order_count,
    ISNULL(SUM(R.cost), 0) AS total_cost,
    ISNULL(SUM(CASE WHEN P.pay_status = N'已退款' THEN P.amount ELSE 0 END), 0) AS total_refund
FROM [User] U
LEFT JOIN Ride_Order R
    ON U.user_id = R.user_id
   AND R.order_status = N'已完成'
LEFT JOIN Payment P
    ON R.order_id = P.order_id
GROUP BY
    U.user_id,
    U.username,
    U.phone,
    U.balance;
GO


CREATE VIEW V_BalanceLog
AS
SELECT
    L.log_id,
    U.username,
    U.phone,
    L.change_type,
    L.related_id,
    L.amount,
    L.balance_after,
    L.remark,
    L.log_time
FROM Balance_Log L
INNER JOIN [User] U ON L.user_id = U.user_id;
GO


CREATE VIEW V_ChargeRule
AS
SELECT
    rule_id,
    rule_name,
    unit_minutes,
    unit_price,
    free_minutes,
    daily_cap,
    effective_time,
    rule_status,
    description
FROM Charge_Rule;
GO


CREATE VIEW V_BikeOperationLog
AS
SELECT
    L.operation_id,
    B.bike_code,
    A.admin_name,
    L.operation_type,
    L.old_status,
    L.new_status,
    OS.station_name AS old_station,
    NS.station_name AS new_station,
    L.operation_time,
    L.remark
FROM Bike_Operation_Log L
INNER JOIN Bike B ON L.bike_id = B.bike_id
LEFT JOIN [Admin] A ON L.admin_id = A.admin_id
LEFT JOIN Station OS ON L.old_station_id = OS.station_id
LEFT JOIN Station NS ON L.new_station_id = NS.station_id;
GO


CREATE VIEW V_FeedbackMaintenance
AS
SELECT
    F.feedback_id,
    U.username,
    B.bike_code,
    F.feedback_type,
    F.content,
    F.feedback_status,
    M.maintenance_id,
    M.maintenance_status,
    M.repair_result,
    F.admin_reply,
    F.feedback_time
FROM Feedback F
INNER JOIN [User] U ON F.user_id = U.user_id
LEFT JOIN Bike B ON F.bike_id = B.bike_id
LEFT JOIN Maintenance M ON F.maintenance_id = M.maintenance_id;
GO


/* =========================================================
   七、测试数据
   ========================================================= */


INSERT INTO [User](username, phone, password_hash)
VALUES
(N'刘雨辰', '13910001001', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'陈思远', '13910001002', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'王梓涵', '13910001003', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'李欣怡', '13910001004', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'赵文博', '13910001005', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'周嘉琪', '13910001006', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'吴俊杰', '13910001007', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'孙若曦', '13910001008', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'郑浩然', '13910001009', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'黄诗涵', '13910001010', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'林子墨', '13910001011', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'何佳宁', '13910001012', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'高铭轩', '13910001013', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'宋雅婷', '13910001014', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2)),
(N'许一鸣', '13910001015', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', '123456'), 2));
GO


INSERT INTO [Admin](admin_name, phone, password_hash, role_name)
VALUES
(N'马建国', '13920002001', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', 'admin123'), 2), N'系统管理员'),
(N'顾明辉', '13920002002', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', 'repair123'), 2), N'维修管理员'),
(N'唐晓琳', '13920002003', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', 'operate123'), 2), N'普通管理员'),
(N'沈志强', '13920002004', CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', 'data123'), 2), N'系统管理员');
GO


INSERT INTO Charge_Rule(rule_name, unit_minutes, unit_price, free_minutes, daily_cap, effective_time, rule_status, description)
VALUES
(N'校园标准计费', 30, 1.00, 0, 20.00, '2026-01-01 00:00:00', N'启用', N'每30分钟1元，单日封顶20元'),
(N'新用户优惠计费', 30, 0.80, 5, 15.00, '2025-09-01 00:00:00', N'停用', N'前5分钟免费，每30分钟0.8元'),
(N'高峰期计费预案', 20, 1.00, 0, 25.00, '2026-09-01 00:00:00', N'停用', N'高峰期每20分钟1元，暂未启用');
GO


INSERT INTO Station(station_name, location, capacity)
VALUES
(N'淮安大学北门停车点', N'淮安大学北门附近', 20),
(N'图书馆停车点', N'淮安大学图书馆东侧', 18),
(N'体育馆停车点', N'淮安大学体育馆门口', 15),
(N'食堂停车点', N'学生食堂南侧', 16),
(N'南门停车点', N'淮安大学南门公交站旁', 14),
(N'实验楼停车点', N'实验楼西侧入口', 12),
(N'宿舍一区停车点', N'宿舍一区生活广场', 22),
(N'宿舍二区停车点', N'宿舍二区主干道旁', 20),
(N'教学楼A区停车点', N'教学楼A区东门', 18),
(N'医务室停车点', N'校医务室门口', 10);
GO


INSERT INTO Bike(bike_code, status, current_station_id, purchase_date)
VALUES
('BIKE001', N'空闲', 1, '2025-01-01'),
('BIKE002', N'空闲', 1, '2025-01-01'),
('BIKE003', N'空闲', 1, '2025-01-02'),
('BIKE004', N'空闲', 1, '2025-01-02'),
('BIKE005', N'空闲', 2, '2025-01-03'),
('BIKE006', N'空闲', 2, '2025-01-03'),
('BIKE007', N'空闲', 2, '2025-01-04'),
('BIKE008', N'空闲', 2, '2025-01-04'),
('BIKE009', N'空闲', 3, '2025-01-05'),
('BIKE010', N'空闲', 3, '2025-01-05'),
('BIKE011', N'空闲', 3, '2025-01-06'),
('BIKE012', N'空闲', 4, '2025-01-06'),
('BIKE013', N'空闲', 4, '2025-01-07'),
('BIKE014', N'空闲', 4, '2025-01-07'),
('BIKE015', N'空闲', 5, '2025-01-08'),
('BIKE016', N'空闲', 5, '2025-01-08'),
('BIKE017', N'空闲', 5, '2025-01-09'),
('BIKE018', N'空闲', 6, '2025-01-09'),
('BIKE019', N'空闲', 6, '2025-01-10'),
('BIKE020', N'空闲', 6, '2025-01-10'),
('BIKE021', N'空闲', 7, '2025-01-11'),
('BIKE022', N'空闲', 7, '2025-01-11'),
('BIKE023', N'空闲', 7, '2025-01-12'),
('BIKE024', N'空闲', 7, '2025-01-12'),
('BIKE025', N'空闲', 8, '2025-01-13'),
('BIKE026', N'空闲', 8, '2025-01-13'),
('BIKE027', N'空闲', 8, '2025-01-14'),
('BIKE028', N'空闲', 8, '2025-01-14'),
('BIKE029', N'空闲', 9, '2025-01-15'),
('BIKE030', N'空闲', 9, '2025-01-15'),
('BIKE031', N'空闲', 9, '2025-01-16'),
('BIKE032', N'空闲', 9, '2025-01-16'),
('BIKE033', N'空闲', 10, '2025-01-17'),
('BIKE034', N'空闲', 10, '2025-01-17'),
('BIKE035', N'空闲', 10, '2025-01-18'),
('BIKE036', N'空闲', 10, '2025-01-18');
GO


INSERT INTO Recharge(user_id, amount, recharge_time, pay_method, recharge_status)
VALUES
(1, 100.00, '2026-06-10 08:30:00', N'微信', N'充值成功'),
(2, 80.00, '2026-06-10 09:15:00', N'支付宝', N'充值成功'),
(3, 60.00, '2026-06-10 10:05:00', N'银行卡', N'充值成功'),
(4, 50.00, '2026-06-11 08:40:00', N'微信', N'充值成功'),
(5, 70.00, '2026-06-11 11:20:00', N'支付宝', N'充值成功'),
(6, 40.00, '2026-06-12 12:10:00', N'微信', N'充值成功'),
(7, 100.00, '2026-06-12 13:35:00', N'银行卡', N'充值成功'),
(8, 30.00, '2026-06-13 09:25:00', N'支付宝', N'充值成功'),
(9, 45.00, '2026-06-13 15:50:00', N'微信', N'充值成功'),
(10, 90.00, '2026-06-14 08:10:00', N'银行卡', N'充值成功'),
(11, 60.00, '2026-06-14 16:45:00', N'微信', N'充值成功'),
(12, 35.00, '2026-06-15 10:30:00', N'支付宝', N'充值成功'),
(13, 120.00, '2026-06-15 18:00:00', N'银行卡', N'充值成功'),
(14, 25.00, '2026-06-16 07:55:00', N'微信', N'充值成功'),
(15, 55.00, '2026-06-16 20:20:00', N'支付宝', N'充值成功'),
(5, 20.00, '2026-06-17 13:00:00', N'微信', N'充值失败'),
(8, 15.00, '2026-06-17 14:10:00', N'银行卡', N'充值失败');
GO


INSERT INTO Ride_Order(user_id, bike_id, start_station_id, target_station_id, end_station_id, start_time, end_time, duration_min, cost, order_status)
VALUES
(1, 1, 1, 2, 2, '2026-06-17 07:45:00', '2026-06-17 08:18:00', 33, 2.00, N'已完成'),
(2, 5, 2, 4, 4, '2026-06-17 08:10:00', '2026-06-17 08:28:00', 18, 1.00, N'已完成'),
(3, 9, 3, 1, 1, '2026-06-17 09:05:00', '2026-06-17 09:55:00', 50, 2.00, N'已完成'),
(4, 12, 4, 7, 7, '2026-06-17 11:30:00', '2026-06-17 12:08:00', 38, 2.00, N'已完成'),
(5, 15, 5, 2, 2, '2026-06-18 07:50:00', '2026-06-18 08:10:00', 20, 1.00, N'已完成'),
(6, 18, 6, 9, 9, '2026-06-18 10:20:00', '2026-06-18 11:35:00', 75, 3.00, N'已完成'),
(7, 21, 7, 3, 3, '2026-06-18 13:15:00', '2026-06-18 14:02:00', 47, 2.00, N'已完成'),
(8, 25, 8, 5, 5, '2026-06-18 16:45:00', '2026-06-18 17:08:00', 23, 1.00, N'已完成'),
(9, 29, 9, 10, 10, '2026-06-19 08:05:00', '2026-06-19 08:39:00', 34, 2.00, N'已完成'),
(10, 33, 10, 6, 6, '2026-06-19 09:20:00', '2026-06-19 09:52:00', 32, 2.00, N'已完成'),
(11, 2, 1, 8, 8, '2026-06-19 12:00:00', '2026-06-19 12:29:00', 29, 1.00, N'已完成'),
(12, 6, 2, 7, 7, '2026-06-19 14:10:00', '2026-06-19 15:30:00', 80, 3.00, N'已完成'),
(13, 10, 3, 4, 4, '2026-06-20 07:30:00', '2026-06-20 07:55:00', 25, 1.00, N'已完成'),
(1, 13, 4, 1, 1, '2026-06-20 09:10:00', '2026-06-20 09:43:00', 33, 2.00, N'已完成'),
(2, 16, 5, 9, 9, '2026-06-20 11:15:00', '2026-06-20 11:59:00', 44, 2.00, N'已完成'),
(3, 19, 6, 2, 2, '2026-06-20 15:25:00', '2026-06-20 16:01:00', 36, 2.00, N'已完成'),
(4, 22, 7, 5, 5, '2026-06-21 08:35:00', '2026-06-21 09:22:00', 47, 2.00, N'已完成'),
(5, 26, 8, 10, 10, '2026-06-21 10:00:00', '2026-06-21 10:19:00', 19, 1.00, N'已完成'),
(6, 30, 9, 3, 3, '2026-06-21 13:10:00', '2026-06-21 14:42:00', 92, 4.00, N'已完成'),
(7, 34, 10, 8, 8, '2026-06-21 18:05:00', '2026-06-21 18:30:00', 25, 1.00, N'已完成'),
(8, 3, 1, 6, 6, '2026-06-22 08:00:00', '2026-06-22 08:44:00', 44, 2.00, N'已完成'),
(9, 7, 2, 1, 1, '2026-06-22 09:40:00', '2026-06-22 10:09:00', 29, 1.00, N'已完成'),
(10, 11, 3, 7, 7, '2026-06-22 16:20:00', '2026-06-22 17:41:00', 81, 3.00, N'已完成'),
(11, 14, 4, 9, 9, '2026-06-23 07:55:00', '2026-06-23 08:22:00', 27, 1.00, N'已完成'),
(12, 17, 5, 4, 4, '2026-06-23 12:30:00', '2026-06-23 13:02:00', 32, 2.00, N'已完成');
GO


INSERT INTO Payment(order_id, amount, pay_time, pay_method, pay_status)
VALUES
(1, 2.00, '2026-06-17 08:19:00', N'余额', N'支付成功'),
(2, 1.00, '2026-06-17 08:29:00', N'微信', N'支付成功'),
(3, 2.00, '2026-06-17 09:56:00', N'支付宝', N'支付成功'),
(4, 2.00, '2026-06-17 12:09:00', N'余额', N'支付成功'),
(5, 1.00, '2026-06-18 08:11:00', N'微信', N'支付成功'),
(6, 3.00, '2026-06-18 11:36:00', N'余额', N'支付成功'),
(7, 2.00, '2026-06-18 14:03:00', N'支付宝', N'支付成功'),
(8, 1.00, '2026-06-18 17:09:00', N'微信', N'支付成功'),
(9, 2.00, '2026-06-19 08:40:00', N'余额', N'支付成功'),
(10, 2.00, '2026-06-19 09:53:00', N'支付宝', N'支付成功'),
(11, 1.00, '2026-06-19 12:30:00', N'微信', N'支付成功'),
(12, 3.00, '2026-06-19 15:31:00', N'余额', N'支付成功'),
(13, 1.00, '2026-06-20 07:56:00', N'微信', N'支付成功'),
(14, 2.00, '2026-06-20 09:44:00', N'余额', N'支付成功'),
(15, 2.00, '2026-06-20 12:00:00', N'支付宝', N'支付成功'),
(16, 2.00, '2026-06-20 16:02:00', N'余额', N'支付成功'),
(17, 2.00, '2026-06-21 09:23:00', N'微信', N'支付成功'),
(18, 1.00, '2026-06-21 10:20:00', N'余额', N'支付成功'),
(19, 4.00, '2026-06-21 14:43:00', N'支付宝', N'支付成功'),
(20, 1.00, '2026-06-21 18:31:00', N'微信', N'支付成功'),
(21, 2.00, '2026-06-22 08:45:00', N'余额', N'支付失败'),
(21, 2.00, '2026-06-22 08:47:00', N'余额', N'支付成功'),
(22, 1.00, '2026-06-22 10:10:00', N'微信', N'支付成功'),
(23, 3.00, '2026-06-22 17:42:00', N'余额', N'支付成功'),
(24, 1.00, '2026-06-23 08:23:00', N'支付宝', N'支付成功'),
(25, 2.00, '2026-06-23 13:03:00', N'微信', N'支付成功');
GO


DECLARE @refund_payment_id INT;
SELECT @refund_payment_id = payment_id FROM Payment WHERE order_id = 15 AND pay_status = N'支付成功';
EXEC usp_RefundPayment @payment_id = @refund_payment_id, @refund_reason = N'用户反馈重复扣费，核实后退款';
GO


DECLARE @cancel_order_id_1 INT;
EXEC usp_StartRide @user_id = 13, @bike_id = 20, @target_station_id = 8;
SELECT @cancel_order_id_1 = MAX(order_id) FROM Ride_Order WHERE user_id = 13 AND bike_id = 20;
UPDATE Ride_Order SET start_time = '2026-06-23 18:20:00' WHERE order_id = @cancel_order_id_1;
EXEC usp_CancelRide @order_id = @cancel_order_id_1, @cancel_reason = N'临时改变行程，取消用车';
GO

DECLARE @cancel_order_id_2 INT;
EXEC usp_StartRide @user_id = 15, @bike_id = 24, @target_station_id = 4;
SELECT @cancel_order_id_2 = MAX(order_id) FROM Ride_Order WHERE user_id = 15 AND bike_id = 24;
UPDATE Ride_Order SET start_time = '2026-06-23 19:05:00' WHERE order_id = @cancel_order_id_2;
EXEC usp_CancelRide @order_id = @cancel_order_id_2, @cancel_reason = N'发现目的地选择错误';
GO

DECLARE @ongoing_order_id_1 INT;
EXEC usp_StartRide @user_id = 14, @bike_id = 35, @target_station_id = 2;
SELECT @ongoing_order_id_1 = MAX(order_id) FROM Ride_Order WHERE user_id = 14 AND bike_id = 35;
UPDATE Ride_Order SET start_time = '2026-06-23 20:10:00' WHERE order_id = @ongoing_order_id_1;
GO

DECLARE @ongoing_order_id_2 INT;
EXEC usp_StartRide @user_id = 15, @bike_id = 36, @target_station_id = 7;
SELECT @ongoing_order_id_2 = MAX(order_id) FROM Ride_Order WHERE user_id = 15 AND bike_id = 36;
UPDATE Ride_Order SET start_time = '2026-06-23 20:30:00' WHERE order_id = @ongoing_order_id_2;
GO


EXEC usp_CreateFeedback @user_id = 1, @order_id = 1, @bike_id = 1, @feedback_type = N'扣费问题', @content = N'订单结束后扣费时间略晚，希望核实';
EXEC usp_CreateFeedback @user_id = 4, @order_id = 4, @bike_id = 12, @feedback_type = N'停车点问题', @content = N'宿舍一区早高峰车位比较紧张';
EXEC usp_CreateFeedback @user_id = 8, @order_id = 8, @bike_id = 25, @feedback_type = N'其他问题', @content = N'车辆定位偶尔刷新较慢';
GO

EXEC usp_CreateFeedback @user_id = 9, @order_id = 9, @bike_id = 31, @feedback_type = N'车辆故障', @content = N'刹车偏松，需要检查';
GO

EXEC usp_CreateFeedback @user_id = 10, @order_id = 10, @bike_id = 32, @feedback_type = N'车辆故障', @content = N'车铃损坏，影响提醒行人';
EXEC usp_FinishMaintenance @maintenance_id = 2, @repair_result = N'已更换车铃并完成安全检查', @cost = 8.00, @new_bike_status = N'空闲', @repair_station_id = 9;
GO

EXEC usp_ReportMaintenance @bike_id = 30, @admin_id = 2, @fault_desc = N'后轮轮圈变形，维修成本过高';
EXEC usp_FinishMaintenance @maintenance_id = 3, @repair_result = N'检测后建议报废处理', @cost = 0.00, @new_bike_status = N'报废';
GO


/* =========================================================
   八、验证查询
   ========================================================= */

SELECT * FROM [User];
SELECT * FROM Station;
SELECT * FROM Bike;
SELECT * FROM Ride_Order;
SELECT * FROM Feedback;
SELECT * FROM Payment;
SELECT * FROM Recharge;
SELECT * FROM Balance_Log;
SELECT * FROM Maintenance;

SELECT * FROM V_BikeStatus;
SELECT * FROM V_UserRideOrder;
SELECT * FROM V_StationBikeCount;
SELECT * FROM V_UserCostSummary;
SELECT * FROM V_BalanceLog;
SELECT * FROM V_FeedbackMaintenance;
GO

