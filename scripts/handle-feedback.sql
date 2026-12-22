USE BikeSharingDB;
GO
CREATE OR ALTER PROCEDURE usp_HandleFeedback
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
