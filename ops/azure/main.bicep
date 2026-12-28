targetScope = 'resourceGroup'

@description('Use a new, dedicated resource group and confirm the region and VM cost before creation.')
param location string = resourceGroup().location

@description('Single trusted client public IPv4, without a CIDR suffix. Only this /32 may reach SSH.')
@minLength(7)
@maxLength(15)
param clientIPv4 string

@description('OpenSSH public key only. Do not provide the private key.')
@minLength(40)
param sshPublicKey string

@description('Select deliberately after checking quota, credits and estimated costs. These sizes are not guaranteed free.')
@allowed([
  'Standard_B2ats_v2'
  'Standard_B2ts_v2'
  'Standard_B2as_v2'
  'Standard_B2s_v2'
])
param vmSize string

@description('Non-root Linux administrator and systemd service user.')
@minLength(2)
@maxLength(32)
param admin string = 'tkadmin'

var name = 'tirokors'
var subnetRange = '10.85.0.0/24'

resource security 'Microsoft.Network/networkSecurityGroups@2024-05-01' = {
  name: '${name}-ssh'
  location: location
  properties: {
    securityRules: [
      {
        name: 'trusted-client'
        properties: {
          priority: 100
          access: 'Allow'
          direction: 'Inbound'
          protocol: 'Tcp'
          sourceAddressPrefix: '${clientIPv4}/32'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '22'
        }
      }
      {
        name: 'deny-other-inbound'
        properties: {
          priority: 110
          access: 'Deny'
          direction: 'Inbound'
          protocol: '*'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
        }
      }
    ]
  }
}

resource network 'Microsoft.Network/virtualNetworks@2024-05-01' = {
  name: '${name}-vnet'
  location: location
  properties: {
    addressSpace: { addressPrefixes: [subnetRange] }
    subnets: [
      {
        name: 'private'
        properties: {
          addressPrefix: subnetRange
          defaultOutboundAccess: false
        }
      }
    ]
  }
}

resource address 'Microsoft.Network/publicIPAddresses@2024-05-01' = {
  name: '${name}-ip'
  location: location
  sku: { name: 'Standard' }
  properties: { publicIPAllocationMethod: 'Static' }
}

resource nic 'Microsoft.Network/networkInterfaces@2024-05-01' = {
  name: '${name}-nic'
  location: location
  properties: {
    networkSecurityGroup: { id: security.id }
    ipConfigurations: [
      {
        name: 'primary'
        properties: {
          subnet: { id: network.properties.subnets[0].id }
          privateIPAllocationMethod: 'Dynamic'
          publicIPAddress: { id: address.id }
        }
      }
    ]
  }
}

resource vm 'Microsoft.Compute/virtualMachines@2024-07-01' = {
  name: name
  location: location
  properties: {
    hardwareProfile: { vmSize: vmSize }
    storageProfile: {
      imageReference: {
        publisher: 'Canonical'
        offer: 'ubuntu-24_04-lts'
        sku: 'server'
        version: 'latest'
      }
      osDisk: {
        createOption: 'FromImage'
        deleteOption: 'Detach'
        managedDisk: { storageAccountType: 'StandardSSD_LRS' }
      }
    }
    osProfile: {
      computerName: name
      adminUsername: admin
      linuxConfiguration: {
        disablePasswordAuthentication: true
        ssh: {
          publicKeys: [
            {
              path: '/home/${admin}/.ssh/authorized_keys'
              keyData: sshPublicKey
            }
          ]
        }
      }
    }
    networkProfile: {
      networkInterfaces: [
        { id: nic.id }
      ]
    }
  }
}

output sshHost string = address.properties.ipAddress
