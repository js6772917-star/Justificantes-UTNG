-- =============================================================
-- Sistema de Justificantes UTNG - Base de datos en SQL Server
-- Ejecutar en SQL Server Management Studio (SSMS) con F5.
-- (No es obligatorio: app.py crea todo solo al arrancar.)
-- =============================================================

IF DB_ID('JustificantesUTNG') IS NULL
    CREATE DATABASE JustificantesUTNG;
GO

USE JustificantesUTNG;
GO

IF OBJECT_ID('dbo.tipoempleado', 'U') IS NULL
CREATE TABLE dbo.tipoempleado (
  idTipoEmpleado INT NOT NULL CONSTRAINT PK_tipoempleado PRIMARY KEY,
  area  NVARCHAR(100) NOT NULL,
  cargo NVARCHAR(100) NOT NULL);
GO

IF OBJECT_ID('dbo.empleado', 'U') IS NULL
CREATE TABLE dbo.empleado (
  idEmpleado     INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_empleado PRIMARY KEY,
  nombre         NVARCHAR(100) NOT NULL,
  apellidoPat    NVARCHAR(100) NOT NULL,
  apellidoMat    NVARCHAR(100) NOT NULL,
  extensionTel   INT NOT NULL,
  fechaRegistro  DATETIME2(0) NOT NULL,
  fechaUltimoAcc DATETIME2(0) NOT NULL,
  nombreUsuario  NVARCHAR(50) NOT NULL CONSTRAINT UQ_empleado_usuario UNIQUE,
  contrasena     NVARCHAR(255) NOT NULL,
  idTipoEmpleado INT NOT NULL CONSTRAINT FK_empleado_tipo REFERENCES dbo.tipoempleado(idTipoEmpleado));
GO

IF OBJECT_ID('dbo.alumno', 'U') IS NULL
CREATE TABLE dbo.alumno (
  noControl   NVARCHAR(20) NOT NULL CONSTRAINT PK_alumno PRIMARY KEY,
  nombre      NVARCHAR(100) NOT NULL,
  apellidoPat NVARCHAR(100) NOT NULL,
  apellidoMat NVARCHAR(100) NOT NULL,
  telefono    NVARCHAR(20) NOT NULL CONSTRAINT DF_alumno_telefono DEFAULT '');
GO

IF OBJECT_ID('dbo.tutorado', 'U') IS NULL
CREATE TABLE dbo.tutorado (
  idEmpleado   INT NOT NULL CONSTRAINT FK_tutorado_empleado REFERENCES dbo.empleado(idEmpleado) ON DELETE CASCADE,
  grupo        NVARCHAR(20) NOT NULL,
  cuatrimestre NVARCHAR(40) NOT NULL,
  CONSTRAINT PK_tutorado PRIMARY KEY (idEmpleado, grupo));
GO

IF OBJECT_ID('dbo.justificante', 'U') IS NULL
CREATE TABLE dbo.justificante (
  idJustificante      INT IDENTITY(1,1) NOT NULL CONSTRAINT PK_justificante PRIMARY KEY,
  noControl           NVARCHAR(20) NOT NULL CONSTRAINT FK_justificante_alumno REFERENCES dbo.alumno(noControl),
  idEmpleado          INT NOT NULL CONSTRAINT FK_justificante_empleado REFERENCES dbo.empleado(idEmpleado),
  estatusJustificante NVARCHAR(20) NOT NULL CONSTRAINT DF_justificante_estatus DEFAULT 'Revisando',
  justAnt             INT NOT NULL CONSTRAINT DF_justificante_ant DEFAULT 0,
  justRest            INT NOT NULL CONSTRAINT DF_justificante_rest DEFAULT 3,
  justAct             INT NOT NULL CONSTRAINT DF_justificante_act DEFAULT 1,
  motivo              NVARCHAR(30) NOT NULL,
  fechaSolicitud      DATE NOT NULL,
  diaJustificados     NVARCHAR(100) NOT NULL,
  cuatrimestre        NVARCHAR(40) NOT NULL,
  observaciones       NVARCHAR(1000) NOT NULL CONSTRAINT DF_justificante_obs DEFAULT '');
GO

IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'idx_just_alumno')
CREATE INDEX idx_just_alumno ON dbo.justificante(noControl, cuatrimestre);
GO

-- Tipos de empleado (los usuarios con contraseña los crea app.py al primer arranque,
-- porque la contraseña se guarda cifrada con hash).
IF NOT EXISTS (SELECT 1 FROM dbo.tipoempleado)
    INSERT INTO dbo.tipoempleado (idTipoEmpleado, area, cargo) VALUES
    (10, N'Dirección', N'Director(a)'),
    (11, N'Secretaría', N'Secretari@'),
    (12, N'Tutoría', N'Tutor(a)');
GO
